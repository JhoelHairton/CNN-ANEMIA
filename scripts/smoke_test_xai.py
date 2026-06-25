"""Smoke test: verifica que las librerias XAI funcionan.

Ejecutar dentro del contenedor:
    docker compose exec ml python scripts/smoke_test_xai.py
"""
from __future__ import annotations

import sys


def main() -> int:
    failures = []

    # pytorch-grad-cam (ADR 0005: HiResCAM)
    try:
        import torch  # noqa: F401
        from pytorch_grad_cam import HiResCAM  # noqa: F401

        print("OK pytorch-grad-cam (HiResCAM disponible)")
    except ImportError as e:
        failures.append(f"pytorch-grad-cam: {e}")

    # captum (ADR 0006: Integrated Gradients)
    try:
        from captum.attr import IntegratedGradients  # noqa: F401

        print("OK captum (IntegratedGradients disponible)")
    except ImportError as e:
        failures.append(f"captum: {e}")

    # quantus
    try:
        import quantus  # noqa: F401

        print(f"OK quantus version {quantus.__version__}")
    except ImportError as e:
        failures.append(f"quantus: {e}")

    # statsmodels (Cochran Q, McNemar)
    try:
        from statsmodels.stats.contingency_tables import cochrans_q, mcnemar  # noqa: F401
        from statsmodels.stats.multitest import multipletests  # noqa: F401
        from statsmodels.stats.power import NormalIndPower  # noqa: F401

        print("OK statsmodels (Cochran Q, McNemar, Holm, power)")
    except ImportError as e:
        failures.append(f"statsmodels: {e}")

    # pingouin (bootstrap CI)
    try:
        import pingouin  # noqa: F401

        print(f"OK pingouin version {pingouin.__version__}")
    except ImportError as e:
        failures.append(f"pingouin: {e}")

    if failures:
        print("", file=sys.stderr)
        print("FAIL: librerias faltantes:", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1

    print("")
    print("OK: stack XAI Ruta B verificado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
