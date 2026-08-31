"""Embedding clients.

The RAG pipeline only needs a *list-of-texts in, list-of-vectors out*
interface, so swapping providers (e.g. OpenAI -> Gemini) is a one-file
change. Both document chunks and questions MUST be embedded with the
same model — they need to live in the same vector space.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.errors import MissingApiKeyError, UpstreamServiceError

BATCH_SIZE = 64  # texts per API call (OpenAI comfortably allows up to 2048)


@runtime_checkable
class BaseEmbedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIEmbedder:
    """OpenAI embeddings with batching."""

    def __init__(self, settings):
        self.settings = settings
        self._client = None

    def _get_client(self):
        if not self.settings.openai_api_key:
            raise MissingApiKeyError(
                "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.settings.openai_api_key)
        return self._client

    def embed(self, texts: list[str]) -> list[list[float]]:
        client = self._get_client()
        vectors: list[list[float]] = []
        for i in range(0, len(texts), BATCH_SIZE):
            batch = texts[i : i + BATCH_SIZE]
            try:
                response = client.embeddings.create(
                    model=self.settings.embedding_model, input=batch
                )
            except Exception as exc:
                raise UpstreamServiceError(
                    f"Embedding API call failed: {exc}"
                ) from exc
            vectors.extend(item.embedding for item in response.data)
        return vectors
