import json
import sys
from multiprocessing import Pool

from chromadb import PersistentClient
from litellm import completion
from openai import OpenAI
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential
from tqdm import tqdm

import os
os.environ.setdefault('LITELLM_LOCAL_MODEL_COST_MAP', 'True')

from app.config import (
    BASE_DIR,
    DB_NAME,
    KNOWLEDGE_BASE_PATH,
    MODEL,
    collection_name,
    embedding_model,
)

# app.config already calls load_dotenv(), so OPENAI_API_KEY is available here.

AVERAGE_CHUNK_SIZE = 1000
EMBED_BATCH_SIZE = 100
CACHE_PATH = BASE_DIR / "chunks_cache.json"

# Bounded retries: wait 10s..240s between attempts, give up after 5 tries
retry_policy = retry(
    wait=wait_exponential(multiplier=1, min=10, max=240),
    stop=stop_after_attempt(5),
    reraise=True,
)

WORKERS = 1

openai = OpenAI()


class Result(BaseModel):
    page_content: str
    metadata: dict


class Chunk(BaseModel):
    headline: str = Field(
        description="A brief heading for this chunk, typically a few words, that is most likely to be surfaced in a query",
    )
    summary: str = Field(
        description="A few sentences summarizing the content of this chunk to answer common questions"
    )
    original_text: str = Field(
        description="The original text of this chunk from the provided document, exactly as is, not changed in any way"
    )

    def as_result(self, document):
        metadata = {"source": document["source"], "type": document["type"]}
        return Result(
            page_content=self.headline + "\n\n" + self.summary + "\n\n" + self.original_text,
            metadata=metadata,
        )


class Chunks(BaseModel):
    chunks: list[Chunk]


def fetch_documents():
    """A homemade version of the LangChain DirectoryLoader"""

    documents = []

    for folder in KNOWLEDGE_BASE_PATH.iterdir():
        if not folder.is_dir():
            continue
        doc_type = folder.name
        for file in folder.rglob("*.md"):
            with open(file, "r", encoding="utf-8") as f:
                documents.append({"type": doc_type, "source": file.as_posix(), "text": f.read()})

    print(f"Loaded {len(documents)} documents")
    return documents


def make_prompt(document):
    how_many = (len(document["text"]) // AVERAGE_CHUNK_SIZE) + 1
    return f"""
You take a document and you split the document into overlapping chunks for a KnowledgeBase.

The document is from the shared drive of a company called Insurellm.
The document is of type: {document["type"]}
The document has been retrieved from: {document["source"]}

A chatbot will use these chunks to answer questions about the company.
You should divide up the document as you see fit, being sure that the entire document is returned across the chunks - don't leave anything out.
This document should probably be split into at least {how_many} chunks, but you can have more or less as appropriate, ensuring that there are individual chunks to answer specific questions.
There should be overlap between the chunks as appropriate; typically about 25% overlap or about 50 words, so you have the same text in multiple chunks for best retrieval results.

For each chunk, you should provide a headline, a summary, and the original text of the chunk.
Together your chunks should represent the entire document with overlap.

Here is the document:

{document["text"]}

Respond with the chunks.
"""


def make_messages(document):
    return [
        {"role": "user", "content": make_prompt(document)},
    ]


@retry_policy
def process_document(document):
    messages = make_messages(document)
    response = completion(model=MODEL, messages=messages, response_format=Chunks)
    reply = response.choices[0].message.content
    doc_as_chunks = Chunks.model_validate_json(reply).chunks
    return [chunk.as_result(document) for chunk in doc_as_chunks]


def create_chunks(documents):
    """
    Create chunks using a number of workers in parallel.
    If you get a rate limit error, set the WORKERS to 1.
    """
    chunks = []
    with Pool(processes=WORKERS) as pool:
        for result in tqdm(
            pool.imap_unordered(process_document, documents),
            total=len(documents),
            desc="Chunking",
        ):
            chunks.extend(result)
    return chunks


def load_or_create_chunks(fresh=False):
    """
    Chunking is the slow, expensive step. Cache its output so that if embedding
    fails later, you can re-run without paying for chunking again.
    Run with --fresh to ignore the cache (e.g. after changing your documents).
    """
    if CACHE_PATH.exists() and not fresh:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        print(f"Loaded {len(data)} cached chunks from {CACHE_PATH.name}")
        return [Result(**item) for item in data]

    documents = fetch_documents()
    chunks = create_chunks(documents)
    CACHE_PATH.write_text(
        json.dumps([c.model_dump() for c in chunks], ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Saved {len(chunks)} chunks to {CACHE_PATH.name}")
    return chunks


@retry_policy
def embed(texts):
    response = openai.embeddings.create(model=embedding_model, input=texts)
    return [e.embedding for e in response.data]


def create_embeddings(chunks):
    chroma = PersistentClient(path=DB_NAME)
    if collection_name in [c.name for c in chroma.list_collections()]:
        chroma.delete_collection(collection_name)
    collection = chroma.get_or_create_collection(collection_name)

    # Send chunks in batches: one giant request can exceed OpenAI's limits
    for start in tqdm(range(0, len(chunks), EMBED_BATCH_SIZE), desc="Embedding"):
        batch = chunks[start : start + EMBED_BATCH_SIZE]
        texts = [chunk.page_content for chunk in batch]
        collection.add(
            ids=[str(start + i) for i in range(len(batch))],
            embeddings=embed(texts),
            documents=texts,
            metadatas=[chunk.metadata for chunk in batch],
        )

    print(f"Vectorstore created with {collection.count()} documents")


if __name__ == "__main__":
    chunks = load_or_create_chunks(fresh="--fresh" in sys.argv)
    create_embeddings(chunks)
    print("Ingestion complete")