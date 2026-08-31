"""HTTP API. Routes are thin: parse/validate here, do the work in RAGService."""
from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile

from app.schemas import DocumentOut, QueryRequest, QueryResponse, SessionDetail, SessionOut

router = APIRouter(prefix="/api")


def _rag(request: Request):
    return request.app.state.rag


@router.get("/health", tags=["meta"])
def health(request: Request):
    rag = _rag(request)
    return {
        "status": "ok",
        "version": "1.0.0",
        "state_store": rag.state.backend_name,
        "api_key_configured": bool(rag.settings.openai_api_key),
        "embedding_model": rag.settings.embedding_model,
        "llm_model": rag.settings.llm_model,
        "index": {
            "documents": len(rag.state.get_documents()),
            "chunks": rag.store.num_chunks,
        },
    }


@router.post("/documents/upload", status_code=201, response_model=DocumentOut)
async def upload_document(request: Request, file: UploadFile = File(...)):
    """Upload a research-paper PDF.

    Validates extension and size (streamed, so oversized files are rejected
    without loading them fully into memory), then runs the ingestion pipeline:
    extract -> clean -> chunk -> embed -> FAISS.
    """
    rag = _rag(request)
    filename = Path(file.filename or "").name  # strip any client-side path
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted (.pdf).")
    max_bytes = rag.settings.max_upload_bytes
    parts, total = [], 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File is larger than the {max_bytes // (1024 * 1024)} MB limit.",
            )
        parts.append(chunk)
    if total == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    data = b"".join(parts)
    doc = await asyncio.to_thread(rag.ingest_pdf, data, filename)
    return doc


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(request: Request):
    return _rag(request).state.get_documents()


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str, request: Request):
    rag = _rag(request)
    if not rag.state.get_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    rag.store.remove_document(document_id)
    (rag.settings.uploads_dir / f"{document_id}.pdf").unlink(missing_ok=True)
    rag.state.remove_document(document_id)
    return Response(status_code=204)


@router.post("/query", response_model=QueryResponse)
def query(payload: QueryRequest, request: Request):
    """Grounded question answering over the uploaded papers (RAG)."""
    return _rag(request).answer(payload.question, payload.session_id)


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(request: Request):
    return _rag(request).state.get_sessions()


@router.post("/sessions", status_code=201)
def create_session(request: Request):
    return {"session_id": _rag(request).state.create_session()}


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(session_id: str, request: Request):
    session = _rag(request).state.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str, request: Request):
    rag = _rag(request)
    if not rag.state.get_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found.")
    rag.state.delete_session(session_id)
    return Response(status_code=204)
