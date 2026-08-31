"""Application entry point.

Run (from the `backend/` directory):
    uvicorn app.main:app --reload --port 8000

Interactive API docs: http://localhost:8000/docs
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import VERSION
from app.api.routes import router
from app.config import Settings, load_settings
from app.errors import AppError
from app.rag.embedder import OpenAIEmbedder
from app.rag.llm_client import OpenAILLM
from app.services.rag_service import RAGService
from app.storage.state_store import build_state_store

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    embedder=None,
    llm=None,
    state_store=None,
) -> FastAPI:
    """Application factory. Tests pass in fake embedders/LLMs and temp dirs."""
    settings = settings or load_settings()
    state_store = state_store or build_state_store(settings)
    embedder = embedder or OpenAIEmbedder(settings)
    llm = llm or OpenAILLM(settings)
    rag = RAGService(settings, embedder, llm, state_store)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        rag.startup()
        yield

    app = FastAPI(
        title="Research Paper AI Assistant API",
        version=VERSION,
        description=(
            "Upload research-paper PDFs and ask grounded questions about them. "
            "RAG pipeline: pypdf -> chunking -> OpenAI embeddings -> FAISS -> LLM."
        ),
        lifespan=lifespan,
    )
    app.state.rag = rag
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.get("/", tags=["meta"])
    def root():
        return {
            "name": "Research Paper AI Assistant API",
            "docs": "/docs",
            "health": "/api/health",
        }

    app.include_router(router)
    return app


app = create_app()
