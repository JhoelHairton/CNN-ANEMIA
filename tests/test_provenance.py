"""Tests unitarios de OE6 — Provenance criptografico (ADR 0003/0004).

Cubren:
    - canonical: serializacion determinista, prohibicion de floats, hashing estable.
    - keys: ECDSA P-256 sign/verify, PEM roundtrip, deteccion de manipulacion, claves cruzadas.
    - chain: encadenado, genesis, verificacion, deteccion de tampering, device desconocido.
    - server: enrollment, submit (acepta/rechaza por device/firma/indice), verificacion.
    - fhir: estructura R4, firma en base64, extensiones de cadena.

Sin dependencias de TensorFlow: solo cripto pura (rapidos, deterministas).
"""
from __future__ import annotations

import base64
import json

import pytest

from src.provenance.canonical import (
    GENESIS_HASH,
    canonical_json,
    ensure_no_floats,
    format_float,
    hash_obj,
)
from src.provenance.chain import (
    ProvenanceChain,
    ProvenanceRecord,
    block_message,
    new_record_id,
)
from src.provenance.fhir import block_to_fhir_provenance
from src.provenance.keys import (
    generate_keypair,
    load_public_key_pem,
    public_key_pem,
    sign,
    sign_hex,
    verify,
    verify_hex,
)
from src.provenance.server import ProvenanceServer, verify_block_for_append


def make_record(device_id: str = "dev1", prediction: str = "anemia", prob: str = "0.900000"):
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


# =====================================================
# canonical
# =====================================================


class TestCanonical:
    def test_deterministic_sorted_keys(self):
        assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'

    def test_no_whitespace(self):
        assert " " not in canonical_json({"a": 1, "c": [1, 2]})

    def test_ensure_no_floats_raises(self):
        with pytest.raises(TypeError):
            ensure_no_floats({"p": 0.5})

    def test_ensure_no_floats_nested_raises(self):
        with pytest.raises(TypeError):
            ensure_no_floats({"x": {"y": [1, 2.0]}})

    def test_ensure_no_floats_ok(self):
        ensure_no_floats({"p": "0.5", "n": 3, "l": [1, "x"], "b": True, "z": None})

    def test_format_float_fixed(self):
        assert format_float(0.9426, 6) == "0.942600"
        assert format_float(1, 6) == "1.000000"

    def test_hash_obj_order_independent(self):
        assert hash_obj({"a": 1, "b": 2}) == hash_obj({"b": 2, "a": 1})


# =====================================================
# keys (ECDSA P-256)
# =====================================================


class TestKeys:
    def test_sign_verify_roundtrip(self):
        k = generate_keypair()
        sig = sign(k, b"hello")
        assert verify(k.public_key(), sig, b"hello")

    def test_verify_fails_on_modified_data(self):
        k = generate_keypair()
        sig = sign(k, b"hello")
        assert not verify(k.public_key(), sig, b"hellp")

    def test_pem_export_import_roundtrip(self):
        k = generate_keypair()
        pub = load_public_key_pem(public_key_pem(k))
        assert verify(pub, sign(k, b"x"), b"x")

    def test_hex_helpers(self):
        k = generate_keypair()
        s = sign_hex(k, b"data")
        assert verify_hex(k.public_key(), s, b"data")
        assert not verify_hex(k.public_key(), s, b"other")

    def test_verify_hex_invalid_hex_is_false(self):
        k = generate_keypair()
        assert not verify_hex(k.public_key(), "zz", b"data")

    def test_cross_key_signature_fails(self):
        k1, k2 = generate_keypair(), generate_keypair()
        assert not verify(k2.public_key(), sign(k1, b"data"), b"data")

    def test_load_non_ec_key_raises(self):
        with pytest.raises(Exception):
            load_public_key_pem("not a pem")


# =====================================================
# chain
# =====================================================


class TestChain:
    def test_append_and_verify_valid(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        for _ in range(3):
            chain.append_record(make_record(), k)
        vr = chain.verify(lambda d: k.public_key())
        assert vr.valid and vr.n_blocks == 3 and not vr.errors

    def test_genesis_block(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        b = chain.append_record(make_record(), k)
        assert b.index == 0 and b.prev_hash == GENESIS_HASH

    def test_blocks_are_linked(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        b0 = chain.append_record(make_record(), k)
        b1 = chain.append_record(make_record(), k)
        assert b1.index == 1 and b1.prev_hash == b0.block_hash

    def test_tampered_record_detected(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        chain.append_record(make_record(prediction="anemia"), k)
        chain.append_record(make_record(prediction="normal"), k)
        object.__setattr__(chain.blocks[0].record, "prediction", "normal")  # tamper
        vr = chain.verify(lambda d: k.public_key())
        assert not vr.valid and vr.first_invalid_index == 0

    def test_unknown_device_invalid(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        chain.append_record(make_record(), k)
        assert not chain.verify(lambda d: None).valid

    def test_dict_roundtrip_preserves_validity(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        chain.append_record(make_record(), k)
        restored = ProvenanceChain.from_dict(json.loads(json.dumps(chain.to_dict())))
        assert restored.verify(lambda d: k.public_key()).valid


# =====================================================
# server
# =====================================================


class TestServer:
    def test_enroll_and_submit_accepted(self):
        k = generate_keypair()
        srv = ProvenanceServer()
        srv.enroll("dev1", public_key_pem(k))
        chain = ProvenanceChain()
        res = srv.submit_block(chain.append_record(make_record("dev1"), k))
        assert res.accepted and res.index == 0

    def test_submit_unknown_device_rejected(self):
        k = generate_keypair()
        srv = ProvenanceServer()
        chain = ProvenanceChain()
        res = srv.submit_block(chain.append_record(make_record("ghost"), k))
        assert not res.accepted and res.reason == "unknown_device"

    def test_submit_bad_signature_rejected(self):
        k, evil = generate_keypair(), generate_keypair()
        srv = ProvenanceServer()
        srv.enroll("dev1", public_key_pem(k))
        chain = ProvenanceChain()
        res = srv.submit_block(chain.append_record(make_record("dev1"), evil))  # firma mala
        assert not res.accepted and res.reason == "bad_signature"

    def test_submit_wrong_index_rejected(self):
        k = generate_keypair()
        srv = ProvenanceServer()
        srv.enroll("dev1", public_key_pem(k))
        chain = ProvenanceChain()
        chain.append_record(make_record("dev1"), k)
        b1 = chain.append_record(make_record("dev1"), k)  # index 1
        res = srv.submit_block(b1)  # servidor espera index 0
        assert not res.accepted and "bad_index" in res.reason

    def test_full_chain_verify(self):
        k = generate_keypair()
        srv = ProvenanceServer()
        srv.enroll("dev1", public_key_pem(k))
        chain = ProvenanceChain()
        for _ in range(4):
            srv.submit_block(chain.append_record(make_record("dev1"), k))
        vr = srv.verify_device_chain("dev1")
        assert vr.valid and vr.n_blocks == 4


class TestVerifyBlockForAppend:
    """Funcion stateless reusada por el servidor en memoria y el backend FastAPI."""

    def test_accepts_valid_genesis(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        b = chain.append_record(make_record(), k)
        res = verify_block_for_append(b, 0, GENESIS_HASH, k.public_key())
        assert res.accepted and res.index == 0

    def test_rejects_bad_index(self):
        k = generate_keypair()
        b = ProvenanceChain().append_record(make_record(), k)
        res = verify_block_for_append(b, 5, GENESIS_HASH, k.public_key())
        assert not res.accepted and "bad_index" in res.reason

    def test_rejects_broken_link(self):
        k = generate_keypair()
        b = ProvenanceChain().append_record(make_record(), k)
        res = verify_block_for_append(b, 0, "f" * 64, k.public_key())
        assert not res.accepted and res.reason == "broken_link"

    def test_rejects_bad_signature(self):
        k, evil = generate_keypair(), generate_keypair()
        b = ProvenanceChain().append_record(make_record(), k)
        res = verify_block_for_append(b, 0, GENESIS_HASH, evil.public_key())
        assert not res.accepted and res.reason == "bad_signature"


# =====================================================
# FHIR
# =====================================================


class TestFHIR:
    def test_fhir_provenance_structure(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        b = chain.append_record(make_record("dev1"), k)
        r = block_to_fhir_provenance(b)
        assert r["resourceType"] == "Provenance"
        assert r["agent"][0]["who"]["identifier"]["value"] == "dev1"
        # R4: signature.type = PROPOSITO de la firma (Author's Signature); el algoritmo
        # ECDSA-SHA256 ya no va en .type (no es valido en R4) sino en una extension.
        assert r["signature"][0]["type"][0]["code"] == "1.2.840.10065.1.12.1.1"
        assert r["signature"][0]["extension"][0]["valueCoding"]["code"] == "1.2.840.10045.4.3.2"

    def test_fhir_signature_is_base64_of_der(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        b = chain.append_record(make_record(), k)
        r = block_to_fhir_provenance(b)
        assert base64.b64decode(r["signature"][0]["data"]).hex() == b.signature

    def test_fhir_chain_extensions(self):
        k = generate_keypair()
        chain = ProvenanceChain()
        b = chain.append_record(make_record(), k)
        urls = [e["url"].split("/")[-1] for e in block_to_fhir_provenance(b)["extension"]]
        assert {"blockIndex", "prevHash", "blockHash"} <= set(urls)
