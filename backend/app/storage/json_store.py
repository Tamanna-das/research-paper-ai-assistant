"""Default state store: a single JSON file with atomic writes.

Zero external services. Swap in MongoStateStore by setting MONGODB_URI —
the interface is identical.
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class JsonStateStore:
    backend_name = "json"

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._data: dict = {"documents": [], "sessions": {}}
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text())
                if isinstance(loaded, dict):
                    self._data = loaded
            except Exception:
                self._data = {"documents": [], "sessions": {}}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False))
        os.replace(tmp, self.path)

    # -- documents ---------------------------------------------------------
    def add_document(self, doc: dict) -> None:
        with self._lock:
            self._data["documents"].append(doc)
            self._save()

    def get_documents(self) -> list[dict]:
        with self._lock:
            return sorted(
                self._data["documents"], key=lambda d: d["created_at"], reverse=True
            )

    def get_document(self, document_id: str) -> dict | None:
        with self._lock:
            for d in self._data["documents"]:
                if d["document_id"] == document_id:
                    return d
            return None

    def remove_document(self, document_id: str) -> None:
        with self._lock:
            self._data["documents"] = [
                d for d in self._data["documents"] if d["document_id"] != document_id
            ]
            self._save()

    # -- sessions ------------------------------------------------------------
    def create_session(self) -> str:
        with self._lock:
            sid = uuid.uuid4().hex[:16]
            self._data["sessions"][sid] = {
                "session_id": sid,
                "created_at": _now(),
                "messages": [],
            }
            self._save()
            return sid

    def get_sessions(self) -> list[dict]:
        with self._lock:
            out = []
            for s in self._data["sessions"].values():
                first_user = next(
                    (m["content"] for m in s["messages"] if m["role"] == "user"), ""
                )
                out.append(
                    {
                        "session_id": s["session_id"],
                        "created_at": s["created_at"],
                        "message_count": len(s["messages"]),
                        "preview": first_user[:80],
                    }
                )
            return sorted(out, key=lambda s: s["created_at"], reverse=True)

    def get_session(self, session_id: str) -> dict | None:
        with self._lock:
            s = self._data["sessions"].get(session_id)
            return dict(s) if s else None

    def ensure_session(self, session_id: str) -> None:
        with self._lock:
            if session_id not in self._data["sessions"]:
                self._data["sessions"][session_id] = {
                    "session_id": session_id,
                    "created_at": _now(),
                    "messages": [],
                }
                self._save()

    def append_message(self, session_id: str, message: dict) -> None:
        with self._lock:
            s = self._data["sessions"].get(session_id)
            if not s:
                return
            s["messages"].append(message)
            self._save()

    def delete_session(self, session_id: str) -> None:
        with self._lock:
            self._data["sessions"].pop(session_id, None)
            self._save()
