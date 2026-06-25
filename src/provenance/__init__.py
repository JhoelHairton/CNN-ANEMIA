"""OE6: Provenance criptografico (cadena tamper-evident + firma ECDSA P-256 + FHIR R4).

ADR 0003: "provenance criptografico" (no "blockchain"): append-only hash chain con firma
per-device + export FHIR Provenance R4. Tamper-evident (Crosby & Wallach 2009).
ADR 0004: ECDSA P-256 con Android Keystore (clave no extraible del TEE) -> non-repudiation.

Modulos:
    canonical : serializacion canonica determinista (contrato de firma cross-platform).
    keys      : ECDSA P-256 keygen/sign/verify (interoperable con Android Keystore).
    chain     : ProvenanceRecord/Block/Chain firmados, tamper-evident.
    server    : verificacion + almacen append-only (enrollment, submit, verify).
    fhir      : export a recurso FHIR Provenance R4.
"""
from src.provenance.canonical import (
    GENESIS_HASH,
    canonical_bytes,
    format_float,
    sha256_file,
    sha256_hex,
)
from src.provenance.chain import (
    ProvenanceBlock,
    ProvenanceChain,
    ProvenanceRecord,
    VerificationResult,
    build_block,
    new_record_id,
    utc_now_iso,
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
from src.provenance.server import ProvenanceServer, SubmitResult, verify_block_for_append

__all__ = [
    "GENESIS_HASH",
    "canonical_bytes",
    "sha256_hex",
    "sha256_file",
    "format_float",
    "ProvenanceRecord",
    "ProvenanceBlock",
    "ProvenanceChain",
    "VerificationResult",
    "build_block",
    "new_record_id",
    "utc_now_iso",
    "generate_keypair",
    "public_key_pem",
    "load_public_key_pem",
    "sign",
    "verify",
    "sign_hex",
    "verify_hex",
    "ProvenanceServer",
    "SubmitResult",
    "verify_block_for_append",
    "block_to_fhir_provenance",
]
