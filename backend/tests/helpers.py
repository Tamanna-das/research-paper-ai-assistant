"""Shared test helpers (no network, no API keys).

The fakes are deterministic: FakeEmbedder is a bag-of-words embedder, so
cosine similarity between two texts is proportional to their content-word
overlap. That is enough to test that retrieval ranks the right chunk first
and that unrelated questions score below the similarity threshold.
"""
from __future__ import annotations

import re
import zlib
from pathlib import Path

from app.config import Settings

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "was", "were",
    "is", "are", "be", "by", "with", "at", "from", "it", "its", "this", "that",
    "as", "how", "what", "which", "when", "where", "who", "why", "many", "much",
    "did", "do", "does", "their", "there", "into", "than", "not", "no", "but",
    "if", "then", "so", "such", "all", "any", "each", "per", "vs", "via",
}


class FakeEmbedder:
    """Deterministic bag-of-words embedder (stable token hash -> dim, tf weight).

    Uses CRC32 instead of Python's built-in hash() so results are identical
    across processes and machines (hash() is salted per process), which keeps
    the test suite fully reproducible.
    """

    def __init__(self, dim: int = 512):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                if len(token) < 3 or token in STOPWORDS:
                    continue
                vec[zlib.crc32(token.encode("utf-8")) % self.dim] += 1.0
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            out.append([v / norm for v in vec])
        return out


class FakeLLM:
    """Returns a canned, citation-bearing answer. Set .fail to simulate outages."""

    def __init__(self):
        self.calls = 0
        self.fail = False

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        self.calls += 1
        if self.fail:
            from app.errors import UpstreamServiceError

            raise UpstreamServiceError("simulated LLM outage")
        assert "CONTEXT:" in user_prompt, "LLM must receive retrieved context"
        return "According to the paper, the study enrolled 148 participants. [1]"


def make_settings(tmp_path: Path, **overrides) -> Settings:
    base = dict(
        openai_api_key="",
        data_dir=tmp_path / "data",
        chunk_size=600,
        chunk_overlap=50,
        top_k=4,
        similarity_threshold=0.15,
        history_turns=3,
    )
    base.update(overrides)
    return Settings(**base)
