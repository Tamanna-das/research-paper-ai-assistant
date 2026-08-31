"""Shared pytest fixtures.

The suite runs with NO API key and NO network: embeddings and the LLM are
deterministic fakes, so the tests exercise the real pipeline logic —
extraction, cleaning, chunking, FAISS indexing/search, threshold filtering,
citation mapping, session persistence, and error paths.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for _p in (str(BACKEND_DIR), str(TESTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.main import create_app  # noqa: E402
from helpers import FakeEmbedder, FakeLLM, make_settings  # noqa: E402

FIXTURES = TESTS_DIR / "fixtures"


@pytest.fixture
def fake_llm():
    return FakeLLM()


@pytest.fixture
def make_client(tmp_path, fake_llm):
    """Factory: build an app with extra settings overrides for specific tests."""
    clients = []

    def _make(**settings_overrides):
        app = create_app(
            settings=make_settings(tmp_path, **settings_overrides),
            embedder=FakeEmbedder(),
            llm=fake_llm,
        )
        client = TestClient(app)
        client.__enter__()
        client.rag = app.state.rag
        clients.append(client)
        return client

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def app_client(make_client):
    return make_client()


@pytest.fixture
def sample_pdf_bytes():
    return (FIXTURES / "sample_paper.pdf").read_bytes()


@pytest.fixture
def sample_paper_b_bytes():
    return (FIXTURES / "sample_paper_b.pdf").read_bytes()


@pytest.fixture
def empty_pdf_bytes():
    return (FIXTURES / "empty_text.pdf").read_bytes()


@pytest.fixture
def corrupted_pdf_bytes():
    return (FIXTURES / "corrupted.pdf").read_bytes()
