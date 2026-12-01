from typing import Literal
from pydantic import BaseModel, Field


class HistoryMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[HistoryMessage] = []


class Source(BaseModel):
    source: str
    type: str
    content: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]