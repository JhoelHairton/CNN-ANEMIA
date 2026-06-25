"""Servidor de verificacion de provenance (OE6, ADR 0003/0004).

Implementa la logica del lado servidor (non-repudiation), independiente del transporte HTTP:
    - enroll(device_id, public_key_pem): registra la clave publica del dispositivo.
    - submit_block(block): verifica firma + enlace de cadena + secuencia, y solo entonces
      anexa (append-only). Rechaza con motivo si algo falla.
    - verify_device_chain(device_id): re-verifica toda la cadena replicada.

La persistencia es pluggable; por defecto en memoria con export/import a dict (JSON). Una capa
FastAPI puede envolver esta clase 1:1 (enroll -> POST /devices, submit -> POST /provenance).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from cryptography.hazmat.primitives.asymmetric import ec

from src.provenance import keys
from src.provenance.canonical import GENESIS_HASH, sha256_hex
from src.provenance.chain import (
    ProvenanceBlock,
    ProvenanceChain,
    VerificationResult,
    block_message,
)


@dataclass(frozen=True)
class SubmitResult:
    """Resultado de submit_block."""

    accepted: bool
    index: Optional[int] = None
    block_hash: Optional[str] = None
    reason: Optional[str] = None  # motivo de rechazo

    def to_dict(self) -> dict:
        return {
            "accepted": self.accepted,
            "index": self.index,
            "block_hash": self.block_hash,
            "reason": self.reason,
        }


def verify_block_for_append(
    block: ProvenanceBlock,
    expected_index: int,
    expected_prev: str,
    public_key: ec.EllipticCurvePublicKey,
) -> SubmitResult:
    """Verificacion stateless de un bloque antes de anexarlo (append-only).

    Reutilizada por ProvenanceServer (en memoria) y por el backend FastAPI (persistente),
    para que la logica de verificacion sea UNICA. Chequea, en orden:
        index secuencial -> enlace prev_hash -> integridad block_hash -> firma ECDSA.

    Args:
        block: bloque a verificar.
        expected_index: indice esperado (= longitud actual de la cadena del device).
        expected_prev: block_hash del ultimo bloque (o GENESIS_HASH si vacia).
        public_key: clave publica enrolada del dispositivo.

    Returns:
        SubmitResult(accepted=True, ...) o (accepted=False, reason=...).
    """
    if block.index != expected_index:
        return SubmitResult(False, reason=f"bad_index(esperado={expected_index})")
    if block.prev_hash != expected_prev:
        return SubmitResult(False, reason="broken_link")
    msg = block_message(block.index, block.prev_hash, block.record)
    if sha256_hex(msg) != block.block_hash:
        return SubmitResult(False, reason="hash_mismatch")
    if not keys.verify_hex(public_key, block.signature, msg):
        return SubmitResult(False, reason="bad_signature")
    return SubmitResult(True, index=block.index, block_hash=block.block_hash)


class ProvenanceServer:
    """Verificador y almacen append-only de cadenas de provenance por dispositivo."""

    def __init__(self) -> None:
        self._devices: Dict[str, str] = {}  # device_id -> public_key_pem
        self._pubkeys: Dict[str, ec.EllipticCurvePublicKey] = {}  # cache
        self._chains: Dict[str, ProvenanceChain] = {}

    # ---- enrollment ----
    def enroll(self, device_id: str, public_key_pem: str) -> None:
        """Registra (o reemplaza) la clave publica de un dispositivo."""
        pub = keys.load_public_key_pem(public_key_pem)  # valida formato
        self._devices[device_id] = public_key_pem
        self._pubkeys[device_id] = pub
        self._chains.setdefault(device_id, ProvenanceChain())

    def is_enrolled(self, device_id: str) -> bool:
        return device_id in self._devices

    def resolver(self, device_id: str) -> Optional[ec.EllipticCurvePublicKey]:
        """device_id -> clave publica enrolada (o None)."""
        return self._pubkeys.get(device_id)

    # ---- ingestion ----
    def submit_block(self, block: ProvenanceBlock) -> SubmitResult:
        """Verifica y, si es valido, anexa el bloque a la cadena del dispositivo."""
        device_id = block.record.device_id
        if device_id not in self._devices:
            return SubmitResult(False, reason="unknown_device")

        chain = self._chains.setdefault(device_id, ProvenanceChain())
        result = verify_block_for_append(
            block, len(chain.blocks), chain.tail_hash, self._pubkeys[device_id]
        )
        if result.accepted:
            chain.blocks.append(block)
        return result

    # ---- queries ----
    def get_chain(self, device_id: str) -> ProvenanceChain:
        return self._chains.get(device_id, ProvenanceChain())

    def verify_device_chain(self, device_id: str) -> VerificationResult:
        return self.get_chain(device_id).verify(self.resolver)

    def to_dict(self) -> dict:
        return {
            "devices": dict(self._devices),
            "chains": {d: c.to_dict() for d, c in self._chains.items()},
        }
