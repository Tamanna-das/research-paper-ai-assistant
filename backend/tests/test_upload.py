"""Upload endpoints: valid PDF, wrong type, empty, oversized, scanned, corrupted,
and document deletion."""


def _upload(client, name, data, content_type="application/pdf"):
    return client.post(
        "/api/documents/upload", files={"file": (name, data, content_type)}
    )


def test_upload_valid_pdf(app_client, sample_pdf_bytes):
    res = _upload(app_client, "sample_paper.pdf", sample_pdf_bytes)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "ready"
    assert body["pages"] >= 5
    assert body["chunks"] > 0
    assert body["file_name"] == "sample_paper.pdf"
    assert body["file_size"] == len(sample_pdf_bytes)

    docs = app_client.get("/api/documents").json()
    assert len(docs) == 1
    assert docs[0]["document_id"] == body["document_id"]

    # health reflects the new index contents
    health = app_client.get("/api/health").json()
    assert health["index"] == {"documents": 1, "chunks": body["chunks"]}


def test_upload_rejects_non_pdf(app_client):
    res = _upload(app_client, "notes.txt", b"just some text", "text/plain")
    assert res.status_code == 400
    assert "PDF" in res.json()["detail"]


def test_upload_rejects_empty_file(app_client):
    res = _upload(app_client, "empty.pdf", b"")
    assert res.status_code == 400


def test_upload_rejects_oversized_file(make_client, sample_pdf_bytes):
    client = make_client(max_upload_bytes=1024)  # 1 KB limit for this test
    res = _upload(client, "sample_paper.pdf", sample_pdf_bytes)
    assert res.status_code == 413


def test_upload_rejects_scanned_or_textless_pdf(app_client, empty_pdf_bytes):
    res = _upload(app_client, "scanned.pdf", empty_pdf_bytes)
    assert res.status_code == 422
    assert "OCR" in res.json()["detail"]


def test_upload_rejects_corrupted_pdf(app_client, corrupted_pdf_bytes):
    res = _upload(app_client, "broken.pdf", corrupted_pdf_bytes)
    assert res.status_code == 422


def test_upload_without_api_key_returns_503_not_500(
    make_client, sample_pdf_bytes
):
    # The fake embedder normally bypasses the key check; use the REAL
    # OpenAIEmbedder with no key to prove graceful degradation.
    from app.rag.embedder import OpenAIEmbedder

    client = make_client()
    client.rag.embedder = OpenAIEmbedder(client.rag.settings)
    res = _upload(client, "sample_paper.pdf", sample_pdf_bytes)
    assert res.status_code == 503
    assert "OPENAI_API_KEY" in res.json()["detail"]
    # and nothing partial was persisted
    assert client.get("/api/documents").json() == []


def test_delete_document(app_client, sample_pdf_bytes):
    doc = _upload(app_client, "sample_paper.pdf", sample_pdf_bytes).json()
    res = app_client.delete(f"/api/documents/{doc['document_id']}")
    assert res.status_code == 204
    assert app_client.get("/api/documents").json() == []
    assert app_client.get("/api/health").json()["index"]["chunks"] == 0
    # deleting again -> 404
    assert app_client.delete(f"/api/documents/{doc['document_id']}").status_code == 404


def test_upload_two_documents_indexes_both(app_client, sample_pdf_bytes, sample_paper_b_bytes):
    a = _upload(app_client, "sample_paper.pdf", sample_pdf_bytes).json()
    b = _upload(app_client, "sample_paper_b.pdf", sample_paper_b_bytes).json()
    docs = app_client.get("/api/documents").json()
    assert {d["document_id"] for d in docs} == {a["document_id"], b["document_id"]}
    assert app_client.rag.store.num_chunks == a["chunks"] + b["chunks"]
