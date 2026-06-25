"""Tests del endpoint PATCH /api/users/{id} (update_user) — hallazgo #31.

El endpoint `update_user` (auth_api.py:86-108) no tenia NINGUNA prueba pese a permitir cambiar
rol, estado (is_active) y contrasena de cualquier usuario: es una superficie sensible (escalada de
privilegios, desactivacion de cuentas). Aqui se cubre:

    - actualizacion parcial de full_name / role / is_active / password,
    - efecto real del cambio de rol (RBAC) y de la desactivacion (login bloqueado),
    - rol invalido -> 422, usuario inexistente -> 404,
    - autorizacion: solo admin; supervisor/promotor -> 403; sin token -> 401.

Mismo patron que test_auth.py (SQLite en /tmp, admin sembrado por test). NO modifica
security.py/auth_api.py: solo prueba el comportamiento existente.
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


def _make_user(admin_token: str, username: str, role: str = "promotor", password: str = "secret1") -> int:
    r = client.post(
        "/api/users",
        headers=_auth(admin_token),
        json={"username": username, "password": password, "role": role},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


# ---- autorizacion / existencia ----


def test_update_requires_token_401():
    # Sin token: dependencia de auth rechaza antes de tocar la BD.
    assert client.patch("/api/users/1", json={"full_name": "X"}).status_code == 401


def test_supervisor_cannot_update_403():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo1", "promotor")
    _make_user(admin, "sup1", "supervisor")
    sup = _login("sup1", "secret1")
    assert client.patch(f"/api/users/{uid}", headers=_auth(sup), json={"full_name": "X"}).status_code == 403


def test_promotor_cannot_update_403():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo2", "promotor")
    _make_user(admin, "promo3", "promotor")
    promo = _login("promo3", "secret1")
    assert client.patch(f"/api/users/{uid}", headers=_auth(promo), json={"role": "admin"}).status_code == 403


def test_update_unknown_user_404():
    admin = _login("admin", "admin123")
    assert client.patch("/api/users/9999", headers=_auth(admin), json={"full_name": "X"}).status_code == 404


# ---- actualizaciones parciales ----


def test_update_full_name():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo4", "promotor")
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"full_name": "Nombre Nuevo"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Nombre Nuevo"
    # No se tocaron otros campos.
    assert r.json()["role"] == "promotor" and r.json()["is_active"] is True


def test_empty_patch_keeps_user_unchanged():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo4b", "promotor")
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={})
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "promotor" and body["is_active"] is True and body["username"] == "promo4b"


def test_update_role_changes_rbac_effect():
    """Subir el rol a admin debe habilitar acciones de admin para ese usuario."""
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo5", "promotor")
    # Antes: promotor no puede listar usuarios.
    promo = _login("promo5", "secret1")
    assert client.get("/api/users", headers=_auth(promo)).status_code == 403
    # Promovemos a admin.
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"role": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    # Despues: con un token nuevo (refleja el rol actual) ya puede listar.
    promo_now = _login("promo5", "secret1")
    assert client.get("/api/users", headers=_auth(promo_now)).status_code == 200


def test_update_invalid_role_422():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo6", "promotor")
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"role": "superuser"})
    assert r.status_code == 422
    # El rol no debe haber cambiado.
    me = client.get("/api/users", headers=_auth(admin)).json()
    assert next(u for u in me if u["id"] == uid)["role"] == "promotor"


def test_deactivate_blocks_login():
    """is_active=False debe impedir el login (login() exige user.is_active)."""
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo7", "promotor")
    assert client.post("/api/auth/login", json={"username": "promo7", "password": "secret1"}).status_code == 200
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.post("/api/auth/login", json={"username": "promo7", "password": "secret1"}).status_code == 401


def test_reactivate_restores_login():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo7b", "promotor")
    client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"is_active": False})
    assert client.post("/api/auth/login", json={"username": "promo7b", "password": "secret1"}).status_code == 401
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"is_active": True})
    assert r.status_code == 200 and r.json()["is_active"] is True
    assert client.post("/api/auth/login", json={"username": "promo7b", "password": "secret1"}).status_code == 200


def test_update_password_takes_effect():
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo8", "promotor", password="secret1")
    r = client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"password": "nuevaclave9"})
    assert r.status_code == 200
    # La contrasena vieja ya no sirve; la nueva si.
    assert client.post("/api/auth/login", json={"username": "promo8", "password": "secret1"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "promo8", "password": "nuevaclave9"}).status_code == 200


def test_update_short_password_422():
    """UserUpdate.password tiene min_length=6: una clave corta debe ser rechazada por validacion."""
    admin = _login("admin", "admin123")
    uid = _make_user(admin, "promo9", "promotor")
    assert client.patch(f"/api/users/{uid}", headers=_auth(admin), json={"password": "123"}).status_code == 422
    # La clave original sigue funcionando (no se aplico el cambio invalido).
    assert client.post("/api/auth/login", json={"username": "promo9", "password": "secret1"}).status_code == 200
