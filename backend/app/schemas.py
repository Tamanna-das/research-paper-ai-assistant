"""Pydantic request/response models (also used by the generated /docs UI)."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# --- Query ---------------------------------------------------------------


class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Natural-language question about the uploaded papers.",
    )
    session_id: Optional[str] = Field(
        None, description="Optional chat session the turn should be persisted to."
    )


class SourceOut(BaseModel):
    index: int
    file_name: str
    page: int
    chunk_index: int
    score: float
    text_snippet: str


class QueryResponse(BaseModel):
    answer: str
    grounded: bool = Field(
        ...,
        description=(
            "False when retrieval found nothing relevant and the model was "
            "not asked to answer (refusal path)."
        ),
    )
    sources: list[SourceOut]
    cited_indices: list[int]
    model: str


# --- Documents ------------------------------------------------------------


class DocumentOut(BaseModel):
    document_id: str
    file_name: str
    pages: int
    chunks: int
    file_size: int
    created_at: str
    status: str


# --- Sessions -------------------------------------------------------------


class SessionOut(BaseModel):
    session_id: str
    created_at: str
    message_count: int
    preview: str


class MessageOut(BaseModel):
    role: str
    content: str
    timestamp: str
    grounded: Optional[bool] = None
    sources: Optional[list[dict[str, Any]]] = None


class SessionDetail(BaseModel):
    session_id: str
    created_at: str
    messages: list[MessageOut]
