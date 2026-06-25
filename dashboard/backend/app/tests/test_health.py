"""Tests del backend FastAPI."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_healthz():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_version_contains_project():
    response = client.get("/version")
    assert response.status_code == 200
    payload = response.json()
    assert payload["project"] == "anemia-cnn-provenance"
    assert payload["ruta"] == "B"
