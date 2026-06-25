"""Cadena de provenance tamper-evident, append-only y firmada (OE6, ADR 0003/0004).

Cada bloque encadena al anterior por hash (Crosby & Wallach 2009: tamper-evident log) y
ademas lleva firma ECDSA P-256 del dispositivo (non-repudiation, cierra el agujero pre-sync
de la "blockchain" original). Mensaje firmado/hasheado de un bloque:

    msg = canonical_bytes({"index", "prev_hash", "record"})
    block_hash = SHA256(msg)
    signature  = ECDSA_P256_sign(device_priv, msg)   (DER, hex)

Verificacion (servidor): recomputa msg, exige block_hash == SHA256(msg), prev_hash ==
block_hash del anterior, index secuencial, y firma valida con la clave publica enrolada del
device. Aunque un atacante recalcule block_hash tras alterar un record (SHA256 es publico),
NO puede re-firmar sin la clave privada del TEE -> la firma falla -> tampering detectado.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from cryptography.hazmat.primitives.asymmetric import ec

from src.provenance import keys
from src.provenance.canonical import (
    GENESIS_HASH,
    canonical_bytes,
    ensure_no_floats,
    sha256_hex,
)

# Resolver: device_id -> clave publica enrolada (o None si desconocido)
PublicKeyResolver = Callable[[str], Optional[ec.EllipticCurvePublicKey]]


def utc_now_iso() -> str:
    """Timestamp UTC ISO-8601 (segundos), p.ej. '2026-05-30T21:45:38Z'."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_record_id() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True)
class ProvenanceRecord:
    """Registro de UNA inferencia (lo que el dispositivo firma).

    Solo strings/ints (contrato de canonicalizacion): probability es string fijo.
    """

    record_id: str
    device_id: str
    timestamp: str
    image_sha256: str
    model_id: str
    model_sha256: str
    prediction: str  # "anemia" | "normal"
    probability: str  # format_float(prob), p.ej. "0.942000"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ProvenanceBlock:
    """Bloque firmado de la cadena."""

    index: int
    prev_hash: str
    record: ProvenanceRecord
    signature: str  # DER hex
    block_hash: str

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def block_message(index: int, prev_hash: str, record: ProvenanceRecord) -> bytes:
    """Bytes canonicos que se hashean y firman para un bloque."""
    content = {"index": index, "prev_hash": prev_hash, "record": record.to_dict()}
    ensure_no_floats(content)
    return canonical_bytes(content)


def build_block(
    index: int,
    prev_hash: str,
    record: ProvenanceRecord,
    private_key: ec.EllipticCurvePrivateKey,
) -> ProvenanceBlock:
    """Construye y firma un bloque (lado dispositivo)."""
    msg = block_message(index, prev_hash, record)
    return ProvenanceBlock(
        index=index,
        prev_hash=prev_hash,
        record=record,
        signature=keys.sign_hex(private_key, msg),
        block_hash=sha256_hex(msg),
    )


@dataclass(frozen=True)
class VerificationResult:
    """Resultado de verificar una cadena."""

    valid: bool
    n_blocks: int
    errors: List[str] = field(default_factory=list)
    first_invalid_index: Optional[int] = None

    def to_dict(self) -> dict:
        return asdict(self)


class ProvenanceChain:
    """Cadena append-only de bloques firmados (lado dispositivo o replica servidor)."""

    def __init__(self, blocks: Optional[List[ProvenanceBlock]] = None) -> None:
        self.blocks: List[ProvenanceBlock] = list(blocks or [])

    @property
    def tail_hash(self) -> str:
        return self.blocks[-1].block_hash if self.blocks else GENESIS_HASH

    def append_record(
        self, record: ProvenanceRecord, private_key: ec.EllipticCurvePrivateKey
    ) -> ProvenanceBlock:
        """Crea, firma y anexa un bloque para `record`."""
        block = build_block(len(self.blocks), self.tail_hash, record, private_key)
        self.blocks.append(block)
        return block

    def verify(self, resolver: PublicKeyResolver) -> VerificationResult:
        """Verifica enlaces, hashes y firmas de toda la cadena.

        Args:
            resolver: funcion device_id -> clave publica enrolada (o None).
        """
        errors: List[str] = []
        first_invalid: Optional[int] = None
        prev = GENESIS_HASH

        for i, b in enumerate(self.blocks):
            block_errs: List[str] = []
            if b.index != i:
                block_errs.append(f"index esperado {i}, encontrado {b.index}")
            if b.prev_hash != prev:
                block_errs.append("prev_hash roto (enlace de cadena invalido)")

            msg = block_message(b.index, b.prev_hash, b.record)
            if sha256_hex(msg) != b.block_hash:
                block_errs.append("block_hash no coincide (record alterado)")

            pub = resolver(b.record.device_id)
            if pub is None:
                block_errs.append(f"device no enrolado: {b.record.device_id}")
            elif not keys.verify_hex(pub, b.signature, msg):
                block_errs.append("firma ECDSA invalida (no-repudiation: alterado)")

            if block_errs and first_invalid is None:
                first_invalid = i
            errors.extend(f"[bloque {i}] {e}" for e in block_errs)
            prev = b.block_hash

        return VerificationResult(
            valid=not errors,
            n_blocks=len(self.blocks),
            errors=errors,
            first_invalid_index=first_invalid,
        )

    def to_dict(self) -> dict:
        return {"blocks": [b.to_dict() for b in self.blocks]}

    @classmethod
    def from_dict(cls, data: dict) -> "ProvenanceChain":
        blocks = [
            ProvenanceBlock(
                index=b["index"],
                prev_hash=b["prev_hash"],
                record=ProvenanceRecord(**b["record"]),
                signature=b["signature"],
                block_hash=b["block_hash"],
            )
            for b in data["blocks"]
        ]
        return cls(blocks)
