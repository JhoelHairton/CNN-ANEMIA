"""CLI orquestador de OE3: estudio de ablacion de fusion tardia (A0-A3).

Entrena las 4 configuraciones con la misma particion/semilla, evalua en test
y compara con McNemar pareado (correccion Holm) + power analysis. Responde H3:
fusionar edad/genero, mejora sobre solo-imagen con este tamano de dataset?

Uso:
    docker compose exec ml python -m src.fusion.run --color-space rgb

Genera:
    data/processed/metadata_contract.json   (contrato edad mean/std para Kotlin)
    results/reports/oe3_ablation_<color_space>.json

El backbone es MobileNetV3-small (mejor balance tamano/AUC en OE2). El espacio
de color por defecto es RGB; HSV/LAB disponibles para replicar el mejor de H1.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.preprocessing.color_spaces import ColorSpace
from src.fusion.ablation import run_ablation


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="OE3 estudio de ablacion de fusion tardia (A0-A3 + McNemar)"
    )
    parser.add_argument(
        "--color-space",
        choices=[c.value for c in ColorSpace],
        default="rgb",
        help="Espacio de color del pipeline (consistente con OE2).",
    )
    parser.add_argument("--config", type=Path, default=None, help="Ruta a config.yaml alternativa")
    parser.add_argument(
        "--epochs", type=int, default=None, help="Override de epochs_max (util para smoke test)"
    )
    args = parser.parse_args(argv)

    try:
        run_ablation(
            config_path=args.config,
            color_space=args.color_space,
            epochs_override=args.epochs,
        )
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
