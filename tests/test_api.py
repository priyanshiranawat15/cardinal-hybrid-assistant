from fastapi.testclient import TestClient

from cardinal.app import app


def test_health():
    with TestClient(app) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_protected_endpoint_requires_bearer():
    with TestClient(app) as client:
        assert client.post("/v1/chat/completions", json={"messages": []}).status_code == 401


def test_hermes_can_discover_hybrid_model():
    with TestClient(app) as client:
        response = client.get(
            "/v1/models",
            headers={"Authorization": "Bearer cardinal-test-bearer-key-32-characters"},
        )
        assert response.status_code == 200
        assert response.json()["data"][0]["id"] == "cardinal-hybrid"
