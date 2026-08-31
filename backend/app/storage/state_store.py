"""Application state: document registry + chat sessions/messages.

Deliberately separate from the vector store: FAISS owns vectors and chunk
text for retrieval; this store owns what the *app* shows the user (document
list, chat history). Two backends share this interface:

* JsonStateStore  — default, zero external services (file on disk)
* MongoStateStore — enable by setting MONGODB_URI in .env
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class StateStore(ABC):
    backend_name = "base"

    # -- documents --
    @abstractmethod
    def add_document(self, doc: dict) -> None: ...

    @abstractmethod
    def get_documents(self) -> list[dict]: ...

    @abstractmethod
    def get_document(self, document_id: str) -> dict | None: ...

    @abstractmethod
    def remove_document(self, document_id: str) -> None: ...

    # -- sessions --
    @abstractmethod
    def create_session(self) -> str: ...

    @abstractmethod
    def get_sessions(self) -> list[dict]: ...

    @abstractmethod
    def get_session(self, session_id: str) -> dict | None: ...

    @abstractmethod
    def ensure_session(self, session_id: str) -> None: ...

    @abstractmethod
    def append_message(self, session_id: str, message: dict) -> None: ...

    @abstractmethod
    def delete_session(self, session_id: str) -> None: ...


def build_state_store(settings) -> StateStore:
    """Pick a backend. MongoDB is used only if configured AND reachable;
    otherwise we fall back to JSON and log a warning."""
    if settings.mongodb_uri:
        try:
            from app.storage.mongo_store import MongoStateStore

            store = MongoStateStore(settings)
            logger.info("State store: MongoDB (db=%s)", settings.mongodb_name)
            return store
        except Exception as exc:
            logger.warning(
                "MongoDB unavailable (%s). Falling back to the JSON state store.", exc
            )
    from app.storage.json_store import JsonStateStore

    store = JsonStateStore(settings.state_dir / "app_state.json")
    logger.info("State store: JSON (%s)", store.path)
    return store
