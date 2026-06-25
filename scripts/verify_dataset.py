"""Verifica el SHA-256 del ZIP descargado de CP-AnemiC.

Uso:
    python scripts/verify_dataset.py path/to/CP-AnemiC.zip

Despues, copiar el hash impreso en config.yaml -> dataset.sha256_zip
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def sha256_file(path: Path, chunk_size: int = 65536) -> str:
    """Calcula SHA-256 de un archivo grande sin cargarlo a RAM."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    if len(sys.argv) != 2:
        print("Uso: python scripts/verify_dataset.py <ruta_al_zip>", file=sys.stderr)
        return 2

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"ERROR: no existe {path}", file=sys.stderr)
        return 1

    print(f"Archivo: {path}")
    print(f"Tamano: {path.stat().st_size:,} bytes")
    print("Calculando SHA-256 ...")
    digest = sha256_file(path)
    print(f"SHA-256: {digest}")
    print("")
    print("Copiar a config.yaml:")
    print(f"  dataset:")
    print(f"    sha256_zip: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
