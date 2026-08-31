"""Application settings.

All runtime configuration comes from environment variables. Copy
`.env.example` to `.env` at the repository root and fill in your key.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_REPO_ROOT = Path(__file__).resolve().parents[2]
_env_file = _REPO_ROOT / ".env"
if _env_file.exists():
    load_dotenv(_env_file)
load_dotenv()  # also honor a .env in the current working directory

DEFAULT_DATA_DIR = _REPO_ROOT / "data"


@dataclass(frozen=True)
class Settings:
    # --- OpenAI -------------------------------------------------------
    openai_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 512

    # --- RAG tuning ---------------------------------------------------
    chunk_size: int = 900            # characters per chunk
    chunk_overlap: int = 100         # overlap between consecutive chunks
    top_k: int = 4                   # number of chunks sent to the LLM
    similarity_threshold: float = 0.15  # cosine score below which a chunk is dropped
    history_turns: int = 3           # recent Q&A turns included for follow-up context

    # --- Upload limits ------------------------------------------------
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # --- Storage ------------------------------------------------------
    data_dir: Path = DEFAULT_DATA_DIR
    mongodb_uri: str = ""            # optional; empty => built-in JSON state store
    mongodb_name: str = "rag_assistant"

    # --- CORS ---------------------------------------------------------
    allowed_origins: tuple = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def index_dir(self) -> Path:
        return self.data_dir / "index"

    @property
    def state_dir(self) -> Path:
        return self.data_dir / "state"


def load_settings() -> Settings:
    """Build Settings from the environment."""
    origins = tuple(
        o.strip()
        for o in os.getenv(
            "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if o.strip()
    )
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-3-small"),
        llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
        llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "512")),
        chunk_size=int(os.getenv("CHUNK_SIZE", "900")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "100")),
        top_k=int(os.getenv("TOP_K", "4")),
        similarity_threshold=float(os.getenv("SIMILARITY_THRESHOLD", "0.15")),
        history_turns=int(os.getenv("HISTORY_TURNS", "3")),
        max_upload_bytes=int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024,
        data_dir=Path(os.getenv("DATA_DIR", str(DEFAULT_DATA_DIR))),
        mongodb_uri=os.getenv("MONGODB_URI", "").strip(),
        mongodb_name=os.getenv("MONGODB_NAME", "rag_assistant"),
        allowed_origins=origins,
    )
