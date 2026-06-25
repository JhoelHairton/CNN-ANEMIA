"""Tests de integracion del backend de provenance (OE7).

Usan FastAPI TestClient sobre SQLite (DATABASE_URL apunta a /tmp antes de importar la app).
Los bloques se firman con src.provenance (mismas primitivas que el dispositivo Android),
de modo que se ejercita el camino real: enrolar -> firmar -> POST -> verificar -> guardar.
"""
from __future__ import annotations

import os
import pathlib

# IMPORTANTE: fijar la BD ANTES de importar la app (el engine se crea al importar app.db).
os.environ["DATABASE_URL"] = "sqlite:////tmp/test_provenance_api.db"
pathlib.Path("/tmp/test_provenance_api.db").unlink(missing_ok=True)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402
from src.provenance.chain import ProvenanceChain, ProvenanceRecord, new_record_id  # noqa: E402
from src.provenance.keys import generate_keypair, public_key_pem  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_db():
    """Estado limpio por test + admin autenticado (los endpoints exigen JWT ahora, ADR 0018)."""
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
    token = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    yield
    client.headers.pop("Authorization", None)


def _record(device_id: str, prediction: str = "anemia", prob: str = "0.900000") -> ProvenanceRecord:
    return ProvenanceRecord(
        record_id=new_record_id(),
        device_id=device_id,
        timestamp="2026-05-30T00:00:00Z",
        image_sha256="a" * 64,
        model_id="mobilenet_v3_small_rgb_int8",
        model_sha256="b" * 64,
        prediction=prediction,
        probability=prob,
    )


def _enroll(device_id: str):
    key = generate_keypair()
    r = client.post(
        "/api/devices", json={"device_id": device_id, "public_key_pem": public_key_pem(key)}
    )
    assert r.status_code == 201, r.text
    return key


def _payload(chain: ProvenanceChain, record: ProvenanceRecord, key) -> dict:
    block = chain.append_record(record, key)
    return {
        "index": block.index,
        "prev_hash": block.prev_hash,
        "record": block.record.to_dict(),
        "signature": block.signature,
        "block_hash": block.block_hash,
    }


# ---- health / version ----


def test_healthz_and_readyz():
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 200  # sqlite responde


# ---- enrollment + submit ----


def test_enroll_invalid_key_400():
    r = client.post("/api/devices", json={"device_id": "dev1", "public_key_pem": "no-pem"})
    assert r.status_code == 400


def test_enroll_and_submit_accepted():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    r = client.post("/api/provenance", json=_payload(chain, _record("dev1"), key))
    assert r.status_code == 201
    body = r.json()
    assert body["accepted"] is True and body["index"] == 0


def test_submit_unknown_device_404():
    key = generate_keypair()
    chain = ProvenanceChain()
    r = client.post("/api/provenance", json=_payload(chain, _record("ghost"), key))
    assert r.status_code == 404


def test_submit_tampered_record_rejected():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    payload = _payload(chain, _record("dev1", prediction="anemia"), key)
    payload["record"]["prediction"] = "normal"  # alterar tras firmar
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 422  # hash_mismatch (record alterado)


def test_submit_out_of_order_index_rejected():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    _payload(chain, _record("dev1"), key)  # bloque 0 (no enviado)
    p1 = _payload(chain, _record("dev1"), key)  # bloque 1
    r = client.post("/api/provenance", json=p1)  # el servidor espera index 0
    assert r.status_code == 422 and "bad_index" in r.json()["detail"]


# ---- chain / verify / fhir / stats ----


def test_chain_and_verify():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    for _ in range(3):
        assert client.post("/api/provenance", json=_payload(chain, _record("dev1"), key)).status_code == 201
    g = client.get("/api/provenance/dev1")
    assert g.json()["n_blocks"] == 3
    v = client.get("/api/provenance/dev1/verify").json()
    assert v["valid"] is True and v["n_blocks"] == 3 and v["errors"] == []


def test_fhir_endpoint():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    client.post("/api/provenance", json=_payload(chain, _record("dev1"), key))
    f = client.get("/api/provenance/dev1/0/fhir")
    assert f.status_code == 200
    assert f.json()["resourceType"] == "Provenance"


def test_stats():
    _enroll("dev1")
    assert client.get("/api/stats").json()["devices"] >= 1


def test_summary_aggregates_in_one_call():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    # 2 anemia + 1 normal
    client.post("/api/provenance", json=_payload(chain, _record("dev1", "anemia"), key))
    client.post("/api/provenance", json=_payload(chain, _record("dev1", "anemia"), key))
    client.post("/api/provenance", json=_payload(chain, _record("dev1", "normal", "0.100000"), key))
    s = client.get("/api/summary").json()
    assert s["total"] == 3 and s["anemia"] == 2 and s["normal"] == 1
    assert s["devices"] == 1
    assert s["per_device"][0]["device_id"] == "dev1"
    assert s["per_device"][0]["anemia"] == 2 and s["per_device"][0]["normal"] == 1
    assert len(s["recent"]) == 3
    assert s["recent"][0]["prediction"] in ("anemia", "normal")


def test_list_devices():
    _enroll("dev1")
    r = client.get("/api/devices")
    assert r.status_code == 200
    body = r.json()
    assert any(d["device_id"] == "dev1" and "n_blocks" in d for d in body)


def test_reenroll_same_key_ok_different_key_rejected():
    # Trust-on-first-use (ADR 0017): misma clave idempotente; clave distinta -> 409.
    pem1 = public_key_pem(generate_keypair())
    assert client.post("/api/devices", json={"device_id": "devx", "public_key_pem": pem1}).status_code == 201
    assert client.post("/api/devices", json={"device_id": "devx", "public_key_pem": pem1}).status_code == 201
    pem2 = public_key_pem(generate_keypair())
    assert client.post("/api/devices", json={"device_id": "devx", "public_key_pem": pem2}).status_code == 409


# ---- geo (ubicación opcional, NO firmada) ----


def test_geo_endpoint_with_location():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    payload = _payload(chain, _record("dev1"), key)
    payload["lat"] = -12.05
    payload["lng"] = -77.04
    assert client.post("/api/provenance", json=payload).status_code == 201
    geo = client.get("/api/geo").json()
    assert len(geo) == 1
    assert geo[0]["lat"] == -12.05 and geo[0]["lng"] == -77.04
    assert geo[0]["prediction"] == "anemia" and geo[0]["device_id"] == "dev1"


def test_geo_excludes_blocks_without_location():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    assert client.post("/api/provenance", json=_payload(chain, _record("dev1"), key)).status_code == 201
    assert client.get("/api/geo").json() == []


def test_case_code_optional_stored_and_returned():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    # con código de caso
    p0 = _payload(chain, _record("dev1"), key)
    p0["case_code"] = "CASO-001"
    p0["dni"] = "12345678"
    p0["patient_name"] = "Nino Ejemplo"
    assert client.post("/api/provenance", json=p0).status_code == 201
    # sin datos (opcional -> anónimo)
    assert client.post("/api/provenance", json=_payload(chain, _record("dev1"), key)).status_code == 201
    blocks = client.get("/api/provenance/dev1").json()["blocks"]
    assert blocks[0]["case_code"] == "CASO-001"
    assert blocks[0]["dni"] == "12345678" and blocks[0]["patient_name"] == "Nino Ejemplo"
    assert blocks[1]["case_code"] is None and blocks[1]["dni"] is None  # anónimo


def test_submit_with_location_does_not_break_signature():
    # La firma se verifica solo sobre los 8 campos del record; lat/lng no la afectan.
    key = _enroll("dev1")
    chain = ProvenanceChain()
    payload = _payload(chain, _record("dev1"), key)
    payload["lat"] = -15.5
    payload["lng"] = -70.13
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 201 and r.json()["accepted"] is True
