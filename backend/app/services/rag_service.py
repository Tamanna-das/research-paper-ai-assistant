"""RAG orchestration: document ingestion and grounded question answering.

Ingestion:  PDF -> extract -> clean -> chunk -> embed -> FAISS -> registry
Query:      question -> embed -> top-k search -> threshold filter
            -> prompt -> LLM -> answer + citations (+ history persistence)
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from app.errors import NoTextExtractedError, ValidationError
from app.rag.chunker import chunk_document
from app.rag.extractor import extract_pages
from app.rag.prompt_builder import REFUSAL_ANSWER, SYSTEM_PROMPT, build_user_prompt
from app.rag.vector_store import FaissVectorStore

MIN_TOTAL_CHARS = 200  # below this a PDF is considered empty/scanned


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_citations(answer: str, max_index: int) -> list[int]:
    """Extract [n] markers from an LLM answer; de-duplicated, order preserved."""
    seen: list[int] = []
    for match in re.findall(r"\[(\d{1,3})\]", answer):
        n = int(match)
        if 1 <= n <= max_index and n not in seen:
            seen.append(n)
    return seen


class RAGService:
    def __init__(self, settings, embedder, llm, state_store):
        self.settings = settings
        self.embedder = embedder
        self.llm = llm
        self.state = state_store
        self.store = FaissVectorStore(persist_dir=settings.index_dir)
        for d in (settings.uploads_dir, settings.index_dir, settings.state_dir):
            d.mkdir(parents=True, exist_ok=True)

    # -- lifecycle -------------------------------------------------------
    def startup(self) -> None:
        self.store.load()

    # -- ingestion ---------------------------------------------------------
    def ingest_pdf(self, data: bytes, file_name: str) -> dict:
        doc_id = uuid.uuid4().hex[:12]
        pages = extract_pages(data)
        total_chars = sum(len(p.text) for p in pages)
        if total_chars < MIN_TOTAL_CHARS:
            raise NoTextExtractedError(
                "No extractable text found. The PDF appears to be empty or scanned "
                "(image-only pages). OCR is not supported in this version."
            )
        chunks = chunk_document(
            pages,
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
            doc_id=doc_id,
            file_name=file_name,
        )
        if not chunks:
            raise NoTextExtractedError("The PDF contained no usable text after cleaning.")
        # Embed BEFORE persisting anything: if the embedding API is down or the
        # key is missing, the user gets an error and no partial state is left behind.
        embeddings = self.embedder.embed([c["text"] for c in chunks])
        (self.settings.uploads_dir / f"{doc_id}.pdf").write_bytes(data)
        self.store.add(embeddings, chunks)
        doc = {
            "document_id": doc_id,
            "file_name": file_name,
            "pages": len(pages),
            "chunks": len(chunks),
            "file_size": len(data),
            "created_at": _now(),
            "status": "ready",
        }
        self.state.add_document(doc)
        return doc

    # -- query -------------------------------------------------------------
    def answer(self, question: str, session_id: str | None = None) -> dict:
        if self.store.num_chunks == 0:
            raise ValidationError(
                "No documents uploaded yet. Upload a research paper first."
            )
        turns = self._recent_turns(session_id)
        q_vec = self.embedder.embed([question])[0]
        candidates = self.store.search(q_vec, k=self.settings.top_k * 3)
        relevant = [
            c for c in candidates if c["score"] >= self.settings.similarity_threshold
        ][: self.settings.top_k]

        if not relevant:
            # Refusal path: we do NOT ask the model to guess. This is the
            # primary anti-hallucination mechanism.
            self._record_turn(session_id, question, REFUSAL_ANSWER, grounded=False, sources=[])
            return {
                "answer": REFUSAL_ANSWER,
                "grounded": False,
                "sources": [],
                "cited_indices": [],
                "model": self.settings.llm_model,
            }

        user_prompt = build_user_prompt(question, relevant, turns)
        raw_answer = self.llm.complete(SYSTEM_PROMPT, user_prompt)
        cited = parse_citations(raw_answer, len(relevant))
        sources = [
            {
                "index": i,
                "file_name": c["file_name"],
                "page": c["page"],
                "chunk_index": c["chunk_index"],
                "score": round(c["score"], 4),
                "text_snippet": c["text"][:240],
            }
            for i, c in enumerate(relevant, start=1)
        ]
        self._record_turn(session_id, question, raw_answer, grounded=True, sources=sources)
        return {
            "answer": raw_answer,
            "grounded": True,
            "sources": sources,
            "cited_indices": cited,
            "model": self.settings.llm_model,
        }

    # -- helpers -------------------------------------------------------------
    def _recent_turns(self, session_id: str | None) -> list[tuple[str, str]]:
        if not session_id:
            return []
        session = self.state.get_session(session_id)
        if not session:
            return []
        msgs = session["messages"]
        turns: list[tuple[str, str]] = []
        i = 0
        while i + 1 < len(msgs):
            if msgs[i]["role"] == "user" and msgs[i + 1]["role"] == "assistant":
                turns.append((msgs[i]["content"], msgs[i + 1]["content"]))
                i += 2
            else:
                i += 1
        return turns[-self.settings.history_turns:]

    def _record_turn(
        self, session_id: str | None, question: str, answer: str, grounded: bool, sources: list[dict]
    ) -> None:
        if not session_id:
            return
        self.state.ensure_session(session_id)
        self.state.append_message(
            session_id, {"role": "user", "content": question, "timestamp": _now()}
        )
        self.state.append_message(
            session_id,
            {
                "role": "assistant",
                "content": answer,
                "grounded": grounded,
                "sources": [
                    {
                        "index": s["index"],
                        "file_name": s["file_name"],
                        "page": s["page"],
                        "score": s["score"],
                    }
                    for s in sources
                ],
                "timestamp": _now(),
            },
        )
