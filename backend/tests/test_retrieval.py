"""Vector retrieval: ranking, cross-document search, metadata integrity."""


def _upload(client, name, data):
    return client.post(
        "/api/documents/upload", files={"file": (name, data, "application/pdf")}
    ).json()


def test_retrieval_finds_relevant_chunk(app_client, sample_pdf_bytes):
    doc = _upload(app_client, "sample_paper.pdf", sample_pdf_bytes)
    rag = app_client.rag

    question = "How many study participants were recruited and what was their age range?"
    vec = rag.embedder.embed([question])[0]
    results = rag.store.search(vec, k=4)

    assert results, "expected at least one retrieved chunk"
    top = results[0]
    assert "148" in top["text"]
    assert top["doc_id"] == doc["document_id"]
    assert top["page"] >= 1
    assert 0 < top["score"] <= 1 + 1e-6


def test_retrieval_ranks_correct_document_first(
    app_client, sample_pdf_bytes, sample_paper_b_bytes
):
    _upload(app_client, "sample_paper.pdf", sample_pdf_bytes)
    _upload(app_client, "sample_paper_b.pdf", sample_paper_b_bytes)
    rag = app_client.rag

    question = "What effect did 200 mg caffeine have on reaction time?"
    results = rag.store.search(rag.embedder.embed([question])[0], k=4)

    assert results, "expected at least one retrieved chunk"
    assert results[0]["file_name"] == "sample_paper_b.pdf"


def test_every_chunk_metadata_is_traceable(app_client, sample_pdf_bytes):
    _upload(app_client, "sample_paper.pdf", sample_pdf_bytes)
    rag = app_client.rag
    for chunk in rag.store._meta:  # internal list; whitebox check on metadata
        assert set(chunk) >= {"doc_id", "file_name", "page", "chunk_index", "text"}


def test_search_empty_index_returns_nothing(make_client):
    client = make_client()
    assert client.rag.store.search([0.1] * 8, k=4) == []
