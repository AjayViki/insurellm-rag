import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.rag.answer import answer_question
from app.schemas import ChatRequest, ChatResponse, Source

logger = logging.getLogger(__name__)

app = FastAPI(title='Insurellm RAG API')

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=['*'],
    allow_headers=['*'],
)


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.post('/chat', response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.history]
    try:
        answer, chunks = answer_question(req.message, history)
    except Exception:
        logger.exception('RAG pipeline failed')
        raise HTTPException(status_code=500, detail='Failed to generate an answer')

    sources = [
        Source(
            source=Path(c.metadata.get('source', '')).name,
            type=c.metadata.get('type', ''),
            content=c.page_content,
        )
        for c in chunks
    ]
    return ChatResponse(answer=answer, sources=sources)