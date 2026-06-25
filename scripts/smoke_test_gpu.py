"""Smoke test: verifica que TensorFlow detecta la GPU correctamente.

Ejecutar dentro del contenedor:
    docker compose exec ml python scripts/smoke_test_gpu.py
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        import tensorflow as tf
    except ImportError as e:
        print(f"FAIL: no se pudo importar tensorflow: {e}", file=sys.stderr)
        return 1

    print(f"TensorFlow version: {tf.__version__}")

    if not tf.__version__.startswith("2.15"):
        print(f"FAIL: version esperada 2.15.x, obtenida {tf.__version__}", file=sys.stderr)
        return 2

    gpus = tf.config.list_physical_devices("GPU")
    print(f"GPUs detectadas: {len(gpus)}")
    for gpu in gpus:
        print(f"  - {gpu}")

    if not gpus:
        print("WARN: no se detectaron GPUs. Verificar NVIDIA Container Toolkit + WSL2.")
        print("      El proyecto puede correr en CPU pero el entrenamiento sera lento (~2h por modelo).")
        return 0

    # Smoke test computacional simple
    print("Ejecutando smoke test computacional (matmul 1024x1024)...")
    a = tf.random.normal((1024, 1024))
    b = tf.random.normal((1024, 1024))
    c = tf.matmul(a, b)
    print(f"  shape: {c.shape}, dtype: {c.dtype}")
    print("  device:", c.device)

    print("")
    print("OK: GPU funcionando correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
