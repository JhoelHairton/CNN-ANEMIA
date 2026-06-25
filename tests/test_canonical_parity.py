"""Test de PARIDAD de canonicalizacion Python <-> Kotlin (A3 / hallazgo #8).

Contexto
--------
El dispositivo Android (Kotlin) FIRMA `block_message` (bytes canonicos) y el servidor
Python los VERIFICA. El modelo de no-repudiacion EXIGE que ambas plataformas produzcan
EXACTAMENTE los mismos bytes; cualquier divergencia (orden de claves, escaping, no-ASCII,
formato de probabilidad, '/' escapado) rompe TODA firma del movil en produccion.

Hasta ahora la suite solo probaba el lado Python contra si mismo. Este modulo introduce un
fixture de "vectores dorados" (`tests/golden_canonical.json`) generado por el propio
`src.provenance.canonical` (NO escrito a mano) que congela el contrato:

    - canonical_json   : el JSON canonico (string) esperado.
    - canonical_bytes_hex : los bytes UTF-8 (hex) que se firman/hashean.
    - sha256           : SHA-256 hex de esos bytes.

Lo que verifica este test (lado Python = regresion):
    1. `canonical_json(obj)` reproduce el canonical_json del fixture.
    2. `canonical_bytes(obj)` reproduce, byte a byte, canonical_bytes_hex.
    3. `sha256_hex(canonical_bytes(obj))` reproduce el sha256 del fixture.
    4. El caso `block_message_genesis` coincide con `chain.block_message(...)`
       (el contrato real que se firma).

>>> SEGUIMIENTO OBLIGATORIO (lado Kotlin) <<<
El MISMO fixture (`tests/golden_canonical.json`) debe validarse como **test instrumentado
JVM** en el modulo Android (JUnit ya declarado en android-app/app/build.gradle.kts):
cargar el JSON, recorrer `cases`, y assertar que
`Canonical.json(obj) == case.canonical_json`,
`Canonical.bytes(obj).toHex() == case.canonical_bytes_hex` y
`Hashing.sha256Hex(Canonical.bytes(obj)) == case.sha256`.
Mientras ese test JVM no exista, la paridad cross-platform NO esta verificada en CI Android
(ver `needs_followup`). Las CLAVES del fixture son ASCII a proposito para que el orden
code-point (Python) coincida con el orden de unidades UTF-16 (Kotlin `sortedBy`), de modo que
este fixture NO depende del hallazgo de orden Unicode (que se trata por separado).

Regenerar el fixture (si cambia deliberadamente el contrato de canonicalizacion):
    python tests/test_canonical_parity.py --regenerate
"""

from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List

import pytest

from src.provenance.canonical import canonical_bytes, canonical_json, sha256_hex
from src.provenance.chain import GENESIS_HASH, ProvenanceRecord, block_message

GOLDEN_PATH = pathlib.Path(__file__).with_name("golden_canonical.json")


def _load_cases() -> List[Dict[str, Any]]:
    with GOLDEN_PATH.open(encoding="utf-8") as f:
        return json.load(f)["cases"]


GOLDEN_CASES = _load_cases()
CASE_IDS = [c["name"] for c in GOLDEN_CASES]


def test_golden_file_exists_and_has_cases():
    assert GOLDEN_PATH.exists(), f"Falta el fixture dorado: {GOLDEN_PATH}"
    assert len(GOLDEN_CASES) >= 5, "El fixture deberia cubrir varios casos del contrato."


@pytest.mark.parametrize("case", GOLDEN_CASES, ids=CASE_IDS)
def test_canonical_json_matches_golden(case: Dict[str, Any]):
    """canonical_json(obj) reproduce el string canonico congelado."""
    assert canonical_json(case["obj"]) == case["canonical_json"]


@pytest.mark.parametrize("case", GOLDEN_CASES, ids=CASE_IDS)
def test_canonical_bytes_hex_matches_golden(case: Dict[str, Any]):
    """canonical_bytes(obj) reproduce, byte a byte, los bytes firmados (hex)."""
    assert canonical_bytes(case["obj"]).hex() == case["canonical_bytes_hex"]


@pytest.mark.parametrize("case", GOLDEN_CASES, ids=CASE_IDS)
def test_sha256_matches_golden(case: Dict[str, Any]):
    """El SHA-256 de los bytes canonicos coincide (hash que ancla la firma/cadena)."""
    assert sha256_hex(canonical_bytes(case["obj"])) == case["sha256"]


def test_no_forward_slash_escaping():
    """Contrato explicito: '/' NO se escapa (Python no escapa; Kotlin tampoco debe)."""
    case = next(c for c in GOLDEN_CASES if c["name"] == "spaces_and_slash")
    assert "/" in case["canonical_json"] and "\\/" not in case["canonical_json"]


def test_non_ascii_is_literal_utf8():
    """ensure_ascii=False: los no-ASCII van literales en UTF-8 (no \\uXXXX)."""
    case = next(c for c in GOLDEN_CASES if c["name"] == "non_ascii_values")
    assert "ñ" in case["canonical_json"] and "你好" in case["canonical_json"]
    # Y los bytes hex deben contener la secuencia UTF-8 de 'ñ' (c3 b1).
    assert "c3b1" in case["canonical_bytes_hex"]


def test_block_message_genesis_matches_chain_contract():
    """El caso del bloque genesis debe igualar EXACTAMENTE chain.block_message(...).

    Asi se garantiza que el fixture refleja el contrato real que firma el dispositivo,
    no una serializacion ad-hoc.
    """
    case = next(c for c in GOLDEN_CASES if c["name"] == "block_message_genesis")
    record = ProvenanceRecord(**case["obj"]["record"])
    expected = block_message(case["obj"]["index"], case["obj"]["prev_hash"], record)
    assert expected == canonical_bytes(case["obj"])
    assert expected.hex() == case["canonical_bytes_hex"]
    assert case["obj"]["prev_hash"] == GENESIS_HASH


# ---------------------------------------------------------------------------
# Regeneracion del fixture (solo manual; NO se ejecuta en la suite).
# Mantiene el fixture sincronizado con canonical.py si el contrato cambia A PROPOSITO.
# ---------------------------------------------------------------------------


def _build_doc() -> Dict[str, Any]:
    """Reconstruye el documento dorado a partir de los `obj` actuales del fixture.

    Recalcula canonical_json/canonical_bytes_hex/sha256 con el modulo de produccion,
    conservando name/description/obj. No inventa datos: solo recomputa derivados.
    """
    with GOLDEN_PATH.open(encoding="utf-8") as f:
        doc = json.load(f)
    for case in doc["cases"]:
        cb = canonical_bytes(case["obj"])
        case["canonical_json"] = cb.decode("utf-8")
        case["canonical_bytes_hex"] = cb.hex()
        case["sha256"] = sha256_hex(cb)
    return doc


def _regenerate() -> None:
    doc = _build_doc()
    with GOLDEN_PATH.open("w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Fixture regenerado: {GOLDEN_PATH} ({len(doc['cases'])} casos)")


if __name__ == "__main__":  # pragma: no cover
    import sys

    if "--regenerate" in sys.argv:
        _regenerate()
    else:
        print("Uso: python tests/test_canonical_parity.py --regenerate")
