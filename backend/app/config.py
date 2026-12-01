import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(override=True)

BASE_DIR = Path(__file__).resolve().parent.parent   # backend/

MODEL = 'openai/gpt-4.1-mini'
DB_NAME = str(BASE_DIR / 'preprocessed_db')
KNOWLEDGE_BASE_PATH = BASE_DIR / 'knowledge-base'
collection_name = 'docs'
embedding_model = 'text-embedding-3-large'

CORS_ORIGINS = os.getenv('CORS_ORIGINS', 'http://localhost:3000').split(',')