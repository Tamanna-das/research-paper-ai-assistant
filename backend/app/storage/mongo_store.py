"""Optional MongoDB state store. Enable with MONGODB_URI in .env.

Collections:
  documents -> {_id: document_id, file_name, pages, chunks, file_size, created_at, status}
  sessions  -> {_id: session_id, created_at, messages: [ ... ]}

The constructor fails fast (3s timeout) if the server is unreachable, so
`build_state_store` can log a warning and fall back to JSON.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _clean(doc: dict) -> dict:
    out = dict(doc)
    if "_id" in out:
        out["document_id"] = str(out.pop("_id"))
    return out


class MongoStateStore:
    backend_name = "mongodb"

    def __init__(self, settings):
        from pymongo import MongoClient

        self._client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)
        self._client.admin.command("ping")  # raises if unreachable
        db = self._client[settings.mongodb_name]
        self._docs = db["documents"]
        self._sessions = db["sessions"]

    # -- documents ---------------------------------------------------------
    def add_document(self, doc: dict) -> None:
        record = {k: v for k, v in doc.items() if k != "document_id"}
        record["_id"] = doc["document_id"]
        self._docs.insert_one(record)

    def get_documents(self) -> list[dict]:
        return [_clean(r) for r in self._docs.find({}).sort("created_at", -1)]

    def get_document(self, document_id: str) -> dict | None:
        row = self._docs.find_one({"_id": document_id})
        return _clean(row) if row else None

    def remove_document(self, document_id: str) -> None:
        self._docs.delete_one({"_id": document_id})

    # -- sessions ------------------------------------------------------------
    def create_session(self) -> str:
        sid = uuid.uuid4().hex[:16]
        self._sessions.insert_one({"_id": sid, "created_at": _now(), "messages": []})
        return sid

    def get_sessions(self) -> list[dict]:
        out = []
        for s in self._sessions.find({}).sort("created_at", -1):
            msgs = s.get("messages", [])
            first_user = next(
                (m.get("content", "") for m in msgs if m.get("role") == "user"), ""
            )
            out.append(
                {
                    "session_id": s["_id"],
                    "created_at": s.get("created_at", ""),
                    "message_count": len(msgs),
                    "preview": first_user[:80],
                }
            )
        return out

    def get_session(self, session_id: str) -> dict | None:
        s = self._sessions.find_one({"_id": session_id})
        if not s:
            return None
        return {
            "session_id": s["_id"],
            "created_at": s.get("created_at", ""),
            "messages": s.get("messages", []),
        }

    def ensure_session(self, session_id: str) -> None:
        self._sessions.update_one(
            {"_id": session_id},
            {"$setOnInsert": {"created_at": _now(), "messages": []}},
            upsert=True,
        )

    def append_message(self, session_id: str, message: dict) -> None:
        self._sessions.update_one(
            {"_id": session_id}, {"$push": {"messages": message}}
        )

    def delete_session(self, session_id: str) -> None:
        self._sessions.delete_one({"_id": session_id})
