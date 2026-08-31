"""Question answering: grounded answers, refusal path, error mapping, history."""

PARTICIPANT_Q = "How many study participants were recruited and what was their age range?"


def _upload(app_client, sample_pdf_bytes):
    return app_client.post(
        "/api/documents/upload",
        files={"file": ("sample_paper.pdf", sample_pdf_bytes, "application/pdf")},
    ).json()


def test_query_returns_grounded_answer_with_sources(app_client, sample_pdf_bytes):
    _upload(app_client, sample_pdf_bytes)
    res = app_client.post("/api/query", json={"question": PARTICIPANT_Q})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["grounded"] is True
    assert "148" in body["answer"]
    assert body["cited_indices"] == [1]
    assert body["sources"][0]["file_name"] == "sample_paper.pdf"
    assert body["sources"][0]["page"] >= 1
    assert body["sources"][0]["score"] > 0
    assert body["model"]


def test_query_refuses_when_nothing_retrieved(app_client, sample_pdf_bytes):
    _upload(app_client, sample_pdf_bytes)
    res = app_client.post(
        "/api/query", json={"question": "What is the capital city of France?"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["grounded"] is False
    assert body["sources"] == []
    assert body["answer"] == "I could not find this in the uploaded papers."
    assert app_client.rag.llm.calls == 0  # the model was never asked to guess


def test_query_without_documents(app_client):
    res = app_client.post("/api/query", json={"question": "Tell me about the methods."})
    assert res.status_code == 400
    assert "Upload" in res.json()["detail"]


def test_query_rejects_too_short_question(app_client):
    res = app_client.post("/api/query", json={"question": "hi"})
    assert res.status_code == 422  # Pydantic validation


def test_query_maps_llm_failure_to_502(app_client, sample_pdf_bytes, fake_llm):
    _upload(app_client, sample_pdf_bytes)
    fake_llm.fail = True
    res = app_client.post("/api/query", json={"question": PARTICIPANT_Q})
    assert res.status_code == 502


def test_query_persists_chat_history(app_client, sample_pdf_bytes):
    _upload(app_client, sample_pdf_bytes)
    session_id = app_client.post("/api/sessions").json()["session_id"]
    res = app_client.post(
        "/api/query", json={"question": PARTICIPANT_Q, "session_id": session_id}
    )
    assert res.status_code == 200

    detail = app_client.get(f"/api/sessions/{session_id}").json()
    assert len(detail["messages"]) == 2
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][0]["content"] == PARTICIPANT_Q
    assert detail["messages"][1]["role"] == "assistant"
    assert detail["messages"][1]["grounded"] is True
    assert detail["messages"][1]["sources"], "assistant message must carry sources"


def test_query_auto_creates_session(app_client, sample_pdf_bytes):
    _upload(app_client, sample_pdf_bytes)
    res = app_client.post(
        "/api/query", json={"question": PARTICIPANT_Q, "session_id": "auto123"}
    )
    assert res.status_code == 200
    assert app_client.get("/api/sessions/auto123").status_code == 200


def test_session_crud(app_client):
    sid = app_client.post("/api/sessions").json()["session_id"]
    assert app_client.get(f"/api/sessions/{sid}").status_code == 200
    sessions = app_client.get("/api/sessions").json()
    assert any(s["session_id"] == sid for s in sessions)
    assert app_client.delete(f"/api/sessions/{sid}").status_code == 204
    assert app_client.get(f"/api/sessions/{sid}").status_code == 404
    assert app_client.delete(f"/api/sessions/{sid}").status_code == 404
