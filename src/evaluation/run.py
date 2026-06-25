"""CLI orquestador de OE8: evaluacion consolidada y estadistica formal de hipotesis.

Corre H1 (re-evalua los 3 modelos de color -> Cochran Q + McNemar/Holm + power) y consolida
los resultados de OE2-OE7 en un reporte multidimensional.

Uso (consolidacion holdout, por defecto):
    docker compose exec ml python -m src.evaluation.run

Uso (validacion cruzada estratificada K-fold REAL, C5/A6/A11):
    docker compose exec ml python -m src.evaluation.run --cv \\
        --arch mobilenet_v3_small --color-space rgb

    Entrena K modelos sobre el conjunto de desarrollo (train+val), manteniendo el
    test holdout intacto, y reporta metricas como media +/- DE por fold.
    \\TODO: ejecutar en el contenedor ml para generar resultados reales (no se ejecuta
    en tests; el costo es K entrenamientos). El codigo NO inventa metricas.

Genera:
    results/reports/oe8_evaluation.json + .md          (modo consolidado)
    results/reports/oe8_cv_<arch>_<cs>.json + .md       (modo --cv)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from src.evaluation.consolidate import (
    REPORTS,
    build_report,
    evaluate_h1_colorspace,
    load_json,
    render_cv_markdown,
    render_markdown,
    run_cross_validation,
)
from src.utils.config import load_config


def run_evaluation(config_path: Optional[Path] = None) -> dict:
    cfg = load_config(config_path) if config_path else load_config()

    print("=== OE8: Evaluacion consolidada ===")
    print("H1: re-evaluando MobileNetV3 por espacio de color (Cochran Q + McNemar/Holm)...")
    h1 = evaluate_h1_colorspace(cfg)

    comparison = load_json(REPORTS / "oe2_comparison.json")
    oe3 = load_json(REPORTS / "oe3_ablation_rgb.json")
    oe4 = load_json(REPORTS / "oe4_xai_rgb.json")
    oe6 = load_json(REPORTS / "oe6_provenance_demo.json")
    oe7 = load_json(REPORTS / "oe7_backend_api.json")

    report = build_report(h1, comparison, oe3, oe4, oe6, oe7)

    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "oe8_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    md = render_markdown(report)
    (REPORTS / "oe8_evaluation.md").write_text(md, encoding="utf-8")

    print("\n" + md)
    print(f"\nResultados: {REPORTS / 'oe8_evaluation.json'} y {REPORTS / 'oe8_evaluation.md'}")
    return report


def run_cv(
    arch: str = "mobilenet_v3_small",
    color_space: str = "rgb",
    config_path: Optional[Path] = None,
    epochs_override: Optional[int] = None,
    select_threshold: bool = False,
) -> dict:
    """Ejecuta la validacion cruzada estratificada K-fold y guarda el reporte.

    \\TODO: invocar en el contenedor ml (entrena K modelos; no corre en la suite).
    Genera results/reports/oe8_cv_<arch>_<color_space>.json y .md con metricas
    media +/- DE por fold. NO inventa numeros: requiere las imagenes reales del
    CP-AnemiC y una corrida efectiva.
    """
    cfg = load_config(config_path) if config_path else load_config()
    result = run_cross_validation(
        cfg,
        arch=arch,
        color_space=color_space,
        config_path=config_path,
        epochs_override=epochs_override,
        select_threshold=select_threshold,
    )

    REPORTS.mkdir(parents=True, exist_ok=True)
    stem = f"oe8_cv_{arch}_{color_space}"
    (REPORTS / f"{stem}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    md = render_cv_markdown(result)
    (REPORTS / f"{stem}.md").write_text(md, encoding="utf-8")

    print("\n" + md)
    print(f"\nResultados: {REPORTS / (stem + '.json')} y {REPORTS / (stem + '.md')}")
    return result


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="OE8 evaluacion consolidada / validacion cruzada")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument(
        "--cv",
        action="store_true",
        help="Ejecuta validacion cruzada estratificada K-fold (C5/A6) en vez del holdout.",
    )
    parser.add_argument(
        "--arch",
        default="mobilenet_v3_small",
        help="Arquitectura para --cv (default mobilenet_v3_small).",
    )
    parser.add_argument(
        "--color-space",
        default="rgb",
        help="Espacio de color para --cv (default rgb).",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=None,
        help="Override de epochs_max (util para pruebas rapidas de --cv).",
    )
    parser.add_argument(
        "--select-threshold",
        action="store_true",
        help="En --cv, elige el punto de operacion (F1) en validacion en vez de 0.5 fijo.",
    )
    args = parser.parse_args(argv)
    try:
        if args.cv:
            run_cv(
                arch=args.arch,
                color_space=args.color_space,
                config_path=args.config,
                epochs_override=args.epochs,
                select_threshold=args.select_threshold,
            )
        else:
            run_evaluation(args.config)
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
