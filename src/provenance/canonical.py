"""Serializacion canonica + hashing para provenance (OE6, ADR 0003/0004).

El cliente Android (Kotlin) y el servidor (Python) deben firmar/verificar EXACTAMENTE los
mismos bytes. Se define una regla de canonicalizacion estricta y determinista:

    canonical_bytes(obj) = json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                      ensure_ascii=False).encode("utf-8")

Reglas del contrato (a reproducir en Kotlin, ver android .../provenance/Canonical.kt):
    - Claves ordenadas por CODE-POINT Unicode (sort_keys de Python). En Kotlin/Java
      `String.compareTo` ordena por unidad UTF-16 y diverge para pares subrogados, por lo
      que el lado Kotlin ordena explicitamente por code-point para producir bytes identicos.
    - INVARIANTE: todas las CLAVES del payload firmado son ASCII (record_id, device_id,
      timestamp, image_sha256, model_id, model_sha256, prediction, probability, e index,
      prev_hash, record). Asi el orden code-point == orden UTF-16 == orden de bytes UTF-8.
    - Sin espacios (separadores "," y ":").
    - UTF-8, sin escape de no-ASCII (ensure_ascii=False); solo se escapan los controles < 0x20
      y \" \\ \n \r \t \b \f (igual que json.dumps; el '/' NO se escapa).
    - El payload firmado SOLO contiene str / int / bool / None / dict / list (NUNCA float):
      los flotantes (p.ej. probabilidad) se serializan como string de formato fijo ANTES de
      canonicalizar, para evitar divergencias de representacion entre plataformas
      (0.1 en Java vs Python, notacion cientifica, etc.).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

GENESIS_HASH = "0" * 64  # prev_hash del bloque genesis


def ensure_no_floats(obj: Any, path: str = "$") -> None:
    """Valida que el objeto NO contenga floats (contrato de firma determinista).

    Raises:
        TypeError: si encuentra un float en cualquier nivel.
    """
    if isinstance(obj, float):
        raise TypeError(
            f"Float prohibido en payload firmado en {path}: usar format_float() -> str."
        )
    if isinstance(obj, dict):
        for k, v in obj.items():
            ensure_no_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            ensure_no_floats(v, f"{path}[{i}]")


def canonical_json(obj: Any) -> str:
    """Devuelve el JSON canonico (string) determinista."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_bytes(obj: Any) -> bytes:
    """Devuelve los bytes UTF-8 canonicos (lo que se firma/hashea).

    Aplica ensure_no_floats en el punto mas bajo: el payload firmado/hasheado NUNCA debe contener
    floats (su representacion diverge entre plataformas y rompe el determinismo del contrato).
    """
    ensure_no_floats(obj)
    return canonical_json(obj).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """SHA-256 en hexadecimal."""
    return hashlib.sha256(data).hexdigest()


def hash_obj(obj: Any) -> str:
    """SHA-256 hex de la serializacion canonica de un objeto."""
    return sha256_hex(canonical_bytes(obj))


def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    """SHA-256 hex de un archivo (para hashear imagen y modelo .tflite)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def format_float(x: float, decimals: int = 6) -> str:
    """Formatea un float como string de decimales fijos (para el payload firmado)."""
    return f"{float(x):.{decimals}f}"
