"""Chunking with LangChain's recursive character splitter.

Chunking is done **per page** (not across the whole document) so that
every chunk keeps an honest `page` value for citations. Long pages are
split into several chunks; pages with almost no text are skipped.
"""
from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.rag.cleaner import clean_text

MIN_PAGE_CHARS = 20  # pages shorter than this (headers/footers only) are skipped


def chunk_document(
    page_texts: list,
    chunk_size: int = 900,
    chunk_overlap: int = 100,
    doc_id: str = "",
    file_name: str = "",
) -> list[dict]:
    """Return a list of chunk dicts: {doc_id, file_name, page, chunk_index, text}."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[dict] = []
    for page in page_texts:
        cleaned = clean_text(page.text)
        if len(cleaned) < MIN_PAGE_CHARS:
            continue
        for piece in splitter.split_text(cleaned):
            piece = piece.strip()
            if not piece:
                continue
            chunks.append(
                {
                    "doc_id": doc_id,
                    "file_name": file_name,
                    "page": page.page_number,
                    "chunk_index": len(chunks),
                    "text": piece,
                }
            )
    return chunks
