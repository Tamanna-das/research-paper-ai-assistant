"""In-process FAISS vector store with per-chunk metadata and disk persistence.

FAISS stores vectors only, so we keep a parallel list of metadata dicts;
every retrieved vector can be traced back to (document, file, page, chunk).

Similarity: vectors are L2-normalized and the index is IndexFlatIP, so the
inner product FAISS reports equals cosine similarity.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

try:
    import faiss
except ImportError:  # pragma: no cover
    faiss = None


def _ntotal(index) -> int:
    """Number of vectors in the index (faiss <1.15: `ntot`, newer: `ntotal`)."""
    return int(index.ntotal if hasattr(index, "ntotal") else index.ntot)


def _remove_ids(index, ids: "np.ndarray") -> None:
    """Remove vector ids (method on the index in newer faiss, top-level fn in older)."""
    if hasattr(index, "remove_ids"):
        index.remove_ids(ids)
    else:  # pragma: no cover - faiss < 1.8 fallback
        faiss.remove_ids(index, ids)


class FaissVectorStore:
    def __init__(self, persist_dir):
        self.persist_dir = Path(persist_dir)
        self._lock = threading.RLock()
        self._index = None  # created lazily when the first vector arrives
        self._meta: list[dict] = []

    # ------------------------------------------------------------------
    @property
    def num_chunks(self) -> int:
        return _ntotal(self._index) if self._index is not None else 0

    def load(self) -> None:
        """Restore the index from disk (called at startup)."""
        index_path = self.persist_dir / "faiss.index"
        meta_path = self.persist_dir / "meta.json"
        if not index_path.exists() or not meta_path.exists():
            logger.info("No persisted FAISS index found; starting empty.")
            return
        with self._lock:
            try:
                self._index = faiss.read_index(str(index_path))
                self._meta = json.loads(meta_path.read_text())
            except Exception as exc:
                logger.warning("Could not load persisted index (%s); resetting.", exc)
                self._index = None
                self._meta = []
                return
            if _ntotal(self._index) != len(self._meta):
                logger.warning("Index/metadata mismatch after load; resetting to empty.")
                self._index = None
                self._meta = []
            else:
                logger.info("Loaded FAISS index: %d chunks.", self.num_chunks)

    def _save(self) -> None:
        if self._index is None:
            return
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(self.persist_dir / "faiss.index"))
        tmp = self.persist_dir / "meta.json.tmp"
        tmp.write_text(json.dumps(self._meta, ensure_ascii=False))
        tmp.replace(self.persist_dir / "meta.json")

    # ------------------------------------------------------------------
    @staticmethod
    def _normalize(vectors: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.maximum(norms, 1e-12)

    def add(self, embeddings: list[list[float]], metadatas: list[dict]) -> None:
        if len(embeddings) != len(metadatas):
            raise ValueError("embeddings and metadatas must have the same length")
        if faiss is None:
            raise RuntimeError("faiss-cpu is not installed.")
        with self._lock:
            vectors = np.asarray(embeddings, dtype="float32")
            if vectors.ndim == 1:
                vectors = vectors.reshape(1, -1)
            if self._index is None:
                self._index = faiss.IndexFlatIP(vectors.shape[1])
            if vectors.shape[1] != self._index.d:
                raise ValueError(
                    f"Embedding dimension {vectors.shape[1]} does not match index "
                    f"dimension {self._index.d}. All documents must use the same "
                    "embedding model."
                )
            self._index.add(self._normalize(vectors))
            self._meta.extend(metadatas)
            self._save()

    def search(self, embedding: list[float], k: int) -> list[dict]:
        """Top-k most similar chunks, each metadata dict augmented with 'score'."""
        with self._lock:
            if self._index is None or _ntotal(self._index) == 0:
                return []
            vector = np.asarray([embedding], dtype="float32")
            if vector.shape[1] != self._index.d:
                raise ValueError("Query embedding dimension does not match the index.")
            k = min(k, _ntotal(self._index))
            scores, ids = self._index.search(self._normalize(vector), k)
            results: list[dict] = []
            for score, idx in zip(scores[0], ids[0]):
                if idx < 0 or idx >= len(self._meta):
                    continue
                chunk = dict(self._meta[idx])
                chunk["score"] = float(score)
                results.append(chunk)
            return results

    def remove_document(self, doc_id: str) -> int:
        """Remove all chunks belonging to a document. Returns how many were removed."""
        with self._lock:
            if self._index is None:
                return 0
            drop = [i for i, m in enumerate(self._meta) if m.get("doc_id") == doc_id]
            if not drop:
                return 0
            _remove_ids(self._index, np.asarray(drop, dtype="int64"))
            drop_set = set(drop)
            self._meta = [m for i, m in enumerate(self._meta) if i not in drop_set]
            if self.num_chunks == 0:
                self._index = faiss.IndexFlatIP(self._index.d)
            self._save()
            return len(drop)
