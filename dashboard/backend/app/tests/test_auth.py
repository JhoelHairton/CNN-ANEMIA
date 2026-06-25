"""Tests de autenticación + control de acceso por rol (plataforma completa, ADR 0018).

Cubre: login (ok/credenciales malas), /me, que los endpoints protegidos exigen token, la jerarquía
de roles (promotor < supervisor < admin), la gestión de usuarios (admin) y reglas (no auto-borrado).
"""
from __future__ import annotations

import os
import pathlib

# Fijar SQLite antes de importar la app (igual que el resto de la suite del backend).
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/test_provenance_api.db")
pathlib.Path("/tmp/test_provenance_api.db").unlink(missing_ok=True)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402
from src.provenance.keys import generate_keypair, public_key_pem  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_db():
    """Tablas limpias + un admin sembrado por test (sin header de auth por defecto)."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add(
            User(
                username="admin",
                full_name="Admin",
                hashed_password=hash_password("admin123"),
                role="admin",
            )
        )
        db.commit()
    yield


def _login(username: str, password: str) -> str:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _make_user(admin_token: str, username: str, role: str, password: str = "secret1") -> None:
    r = client.post(
        "/api/users",
        headers=_auth(admin_token),
        json={"username": username, "password": password, "role": role},
    )
    assert r.status_code == 201, r.text


# ---- login ----


def test_login_ok_returns_token_and_role():
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "admin"
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_bad_password_401():
    assert client.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code == 401


def test_login_unknown_user_401():
    assert client.post("/api/auth/login", json={"username": "ghost", "password": "x"}).status_code == 401


# ---- /me + token requerido ----


def test_me_requires_token():
    assert client.get("/api/auth/me").status_code == 401


def test_me_with_token_ok():
    tok = _login("admin", "admin123")
    r = client.get("/api/auth/me", headers=_auth(tok))
    assert r.status_code == 200 and r.json()["username"] == "admin"


# ---- endpoints protegidos ----


def test_stats_requires_token():
    assert client.get("/api/stats").status_code == 401


def test_stats_with_token_ok():
    tok = _login("admin", "admin123")
    assert client.get("/api/stats", headers=_auth(tok)).status_code == 200


# ---- RBAC ----


def test_admin_can_create_user_and_it_can_login():
    tok = _login("admin", "admin123")
    _make_user(tok, "sup1", "supervisor")
    tok2 = _login("sup1", "secret1")
    assert client.get("/api/auth/me", headers=_auth(tok2)).json()["role"] == "supervisor"


def test_supervisor_cannot_list_users_403():
    tok = _login("admin", "admin123")
    _make_user(tok, "sup2", "supervisor")
    sup = _login("sup2", "secret1")
    assert client.get("/api/users", headers=_auth(sup)).status_code == 403


def test_promotor_cannot_read_stats_403():
    tok = _login("admin", "admin123")
    _make_user(tok, "promo1", "promotor")
    promo = _login("promo1", "secret1")
    assert client.get("/api/stats", headers=_auth(promo)).status_code == 403


def test_promotor_can_use_write_path_201():
    tok = _login("admin", "admin123")
    _make_user(tok, "promo2", "promotor")
    promo = _login("promo2", "secret1")
    r = client.post(
        "/api/devices",
        headers=_auth(promo),
        json={"device_id": "d1", "public_key_pem": public_key_pem(generate_keypair())},
    )
    assert r.status_code == 201


def test_create_invalid_role_422():
    tok = _login("admin", "admin123")
    r = client.post(
        "/api/users",
        headers=_auth(tok),
        json={"username": "bad1", "password": "secret1", "role": "superuser"},
    )
    assert r.status_code == 422


def test_cannot_delete_self_400():
    tok = _login("admin", "admin123")
    me = client.get("/api/auth/me", headers=_auth(tok)).json()
    assert client.delete(f"/api/users/{me['id']}", headers=_auth(tok)).status_code == 400


def test_admin_delete_user_204():
    tok = _login("admin", "admin123")
    _make_user(tok, "tmp1", "promotor")
    uid = next(u["id"] for u in client.get("/api/users", headers=_auth(tok)).json() if u["username"] == "tmp1")
    assert client.delete(f"/api/users/{uid}", headers=_auth(tok)).status_code == 204


def test_change_own_password():
    tok = _login("admin", "admin123")
    r = client.post(
        "/api/auth/change-password",
        headers=_auth(tok),
        json={"current_password": "admin123", "new_password": "nuevapass1"},
    )
    assert r.status_code == 204
    assert client.post("/api/auth/login", json={"username": "admin", "password": "admin123"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "nuevapass1"}).status_code == 200


def test_change_password_wrong_current_400():
    tok = _login("admin", "admin123")
    r = client.post(
        "/api/auth/change-password",
        headers=_auth(tok),
        json={"current_password": "incorrecta", "new_password": "nuevapass1"},
    )
    assert r.status_code == 400
