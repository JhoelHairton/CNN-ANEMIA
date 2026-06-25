"""Tests de DETECCION DE MANIPULACION de la cadena de provenance (chain tamper) — hallazgo #58/#31.

La garantia central del aporte de provenance (ADR 0003/0004) es que cualquier alteracion de un
bloque ya firmado se detecta: o bien el servidor RECHAZA el bloque al ingerirlo (POST /api/provenance),
o bien GET /api/provenance/{id}/verify marca la cadena como invalida. Estos tests ejercitan, en el
limite HTTP real, los vectores de manipulacion:

INGESTA (POST /api/provenance) -> debe rechazar con 422 y el motivo correcto:
    - record alterado (prediction / probability)  -> hash_mismatch
    - prev_hash roto                               -> broken_link
    - block_hash alterado                          -> hash_mismatch
    - firma forjada (clave equivocada)             -> bad_signature
    - index fuera de secuencia                     -> bad_index
    - dispositivo no enrolado                      -> 404 unknown_device

ALMACEN (corrupcion directa de una fila ya aceptada) -> GET .../verify debe reportar valid=False:
    - alterar el record_json de un bloque persistido y re-verificar la cadena completa.

Los bloques validos se firman con src.provenance (las MISMAS primitivas que el dispositivo
Android), de modo que se prueba el camino real enrolar -> firmar -> POST -> verificar.
NO modifica security.py/auth_api.py ni codigo fuente: solo prueba el comportamiento existente.
"""
from __future__ import annotations

import json
import os
import pathlib

# Fijar SQLite antes de importar la app (el engine se crea al importar app.db).
os.environ["DATABASE_URL"] = "sqlite:////tmp/test_provenance_api.db"
pathlib.Path("/tmp/test_provenance_api.db").unlink(missing_ok=True)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import BlockRow, User  # noqa: E402
from app.security import hash_password  # noqa: E402
from src.provenance.chain import ProvenanceChain, ProvenanceRecord, new_record_id  # noqa: E402
from src.provenance.keys import generate_keypair, public_key_pem  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_db():
    """Estado limpio por test + admin autenticado (los endpoints exigen JWT, ADR 0018)."""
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


# ---- control positivo ----


def test_untampered_block_accepted():
    """Control: un bloque integro se acepta (para que los rechazos sean significativos)."""
    key = _enroll("dev1")
    r = client.post("/api/provenance", json=_payload(ProvenanceChain(), _record("dev1"), key))
    assert r.status_code == 201 and r.json()["accepted"] is True


# ---- manipulacion en INGESTA (POST) ----


def test_tamper_prediction_rejected_hash_mismatch():
    key = _enroll("dev1")
    payload = _payload(ProvenanceChain(), _record("dev1", prediction="anemia"), key)
    payload["record"]["prediction"] = "normal"  # alterar el veredicto tras firmar
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 422 and r.json()["detail"] == "hash_mismatch"


def test_tamper_probability_rejected_hash_mismatch():
    key = _enroll("dev1")
    payload = _payload(ProvenanceChain(), _record("dev1", prob="0.900000"), key)
    payload["record"]["probability"] = "0.100000"  # bajar la probabilidad tras firmar
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 422 and r.json()["detail"] == "hash_mismatch"


def test_tamper_block_hash_rejected_hash_mismatch():
    key = _enroll("dev1")
    payload = _payload(ProvenanceChain(), _record("dev1"), key)
    payload["block_hash"] = "f" * 64  # block_hash que no corresponde al mensaje
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 422 and r.json()["detail"] == "hash_mismatch"


def test_tamper_prev_hash_rejected_broken_link():
    key = _enroll("dev1")
    payload = _payload(ProvenanceChain(), _record("dev1"), key)
    payload["prev_hash"] = "e" * 64  # genesis espera prev_hash = 0*64
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 422 and r.json()["detail"] == "broken_link"


def test_forged_signature_rejected_bad_signature():
    """Bloque integro en hash pero FIRMADO con otra clave (clave equivocada/forjada)."""
    _enroll("dev1")
    evil = generate_keypair()  # clave NO enrolada para dev1
    payload = _payload(ProvenanceChain(), _record("dev1"), evil)
    r = client.post("/api/provenance", json=payload)
    assert r.status_code == 422 and r.json()["detail"] == "bad_signature"


def test_recompute_hash_after_tamper_still_fails_signature():
    """Atacante astuto: altera el record Y recalcula block_hash coherente.

    El hash vuelve a cuadrar (SHA-256 es publico), pero NO puede re-firmar sin la clave privada
    del TEE -> la verificacion de firma falla. Esta es la propiedad de no-repudiacion que la
    cadena-de-hashes sola no daba.
    """
    from src.provenance.canonical import sha256_hex
    from src.provenance.chain import block_message

    key = _enroll("dev1")
    payload = _payload(ProvenanceChain(), _record("dev1", prediction="anemia"), key)
    # 1) alterar el record
    payload["record"]["prediction"] = "normal"
    tampered_record = ProvenanceRecord(**payload["record"])
    # 2) recalcular un block_hash COHERENTE con el record alterado
    msg = block_message(payload["index"], payload["prev_hash"], tampered_record)
    payload["block_hash"] = sha256_hex(msg)  # ahora hash_mismatch ya no aplica
    r = client.post("/api/provenance", json=payload)
    # La firma sigue siendo la del record original -> no valida el mensaje alterado.
    assert r.status_code == 422 and r.json()["detail"] == "bad_signature"


def test_out_of_order_index_rejected_bad_index():
    key = _enroll("dev1")
    chain = ProvenanceChain()
    _payload(chain, _record("dev1"), key)  # bloque 0 (no enviado al servidor)
    p1 = _payload(chain, _record("dev1"), key)  # bloque 1
    r = client.post("/api/provenance", json=p1)  # el servidor espera index 0
    assert r.status_code == 422 and "bad_index" in r.json()["detail"]


def test_tamper_on_unknown_device_404():
    key = generate_keypair()  # device jamas enrolado
    r = client.post("/api/provenance", json=_payload(ProvenanceChain(), _record("ghost"), key))
    assert r.status_code == 404 and r.json()["detail"] == "unknown_device"


# ---- manipulacion en el ALMACEN (cadena ya aceptada) ----


def test_verify_detects_tamper_in_stored_chain():
    """Se aceptan 3 bloques validos; luego se corrompe una fila en la BD y se re-verifica.

    GET /api/provenance/{id}/verify debe re-ejecutar la verificacion sobre los bytes persistidos
    y reportar la cadena como invalida, senalando el primer bloque alterado.
    """
    key = _enroll("dev1")
    chain = ProvenanceChain()
    for _ in range(3):
        assert client.post("/api/provenance", json=_payload(chain, _record("dev1"), key)).status_code == 201
    # Cadena integra de partida.
    v0 = client.get("/api/provenance/dev1/verify").json()
    assert v0["valid"] is True and v0["n_blocks"] == 3 and v0["errors"] == []

    # Corromper el record_json del bloque 1 directamente en el almacen (simula manipulacion de BD).
    with SessionLocal() as db:
        row = db.execute(
            select(BlockRow).where(BlockRow.device_id == "dev1", BlockRow.block_index == 1)
        ).scalar_one()
        rec = json.loads(row.record_json)
        rec["prediction"] = "normal" if rec["prediction"] == "anemia" else "anemia"
        row.record_json = json.dumps(rec)
        db.commit()

    v1 = client.get("/api/provenance/dev1/verify").json()
    assert v1["valid"] is False
    assert v1["first_invalid_index"] == 1
    assert any("bloque 1" in e for e in v1["errors"])
