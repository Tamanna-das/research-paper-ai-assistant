def test_health_returns_ok(app_client):
    res = app_client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["state_store"] == "json"
    assert body["api_key_configured"] is False
    assert body["index"] == {"documents": 0, "chunks": 0}
    assert body["embedding_model"]
    assert body["llm_model"]


def test_root_lists_docs_location(app_client):
    res = app_client.get("/")
    assert res.status_code == 200
    assert res.json()["docs"] == "/docs"
