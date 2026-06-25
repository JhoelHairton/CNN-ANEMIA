"""Pipeline orquestador del preprocesamiento (OE1).

Ejecuta en orden:
    1. Carga metadata (dataset.py)
    2. Quality control (quality_control.py)
    3. Particion estratificada (partition.py)
    4. Guarda partition.json + quality_report.csv

Uso CLI:
    docker compose exec ml python -m src.preprocessing.pipeline \\
        --csv data/raw/cp-anemic/metadata.csv \\
        --output-dir data/processed
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

import pandas as pd
from tqdm import tqdm

from src.preprocessing.dataset import load_metadata
from src.preprocessing.partition import save_partition, stratified_split, verify_no_leak
from src.preprocessing.quality_control import (
    DEFAULT_LAPLACIAN_MIN,
    DEFAULT_OVEREXPOSURE_MAX_PCT,
    DEFAULT_UNDEREXPOSURE_MAX_PCT,
    assess_quality_from_path,
)
from src.utils import SEED, fix_seeds, load_config


def run_quality_control(
    df: pd.DataFrame,
    laplacian_min: float = DEFAULT_LAPLACIAN_MIN,
    overexposure_max_pct: float = DEFAULT_OVEREXPOSURE_MAX_PCT,
    underexposure_max_pct: float = DEFAULT_UNDEREXPOSURE_MAX_PCT,
    path_column: str = "image_path_abs",
) -> pd.DataFrame:
    """Aplica quality control a cada imagen del DataFrame.

    Args:
        df: DataFrame con la columna path_column.
        thresholds.
        path_column: nombre de la columna con la ruta absoluta.

    Returns:
        DataFrame con columnas adicionales: focus, overexposure_pct, underexposure_pct, qc_passed.
    """
    if path_column not in df.columns:
        raise ValueError(f"Columna '{path_column}' no encontrada.")

    records = []
    for _, row in tqdm(df.iterrows(), total=len(df), desc="Quality control"):
        result = assess_quality_from_path(
            row[path_column],
            laplacian_min=laplacian_min,
            overexposure_max_pct=overexposure_max_pct,
            underexposure_max_pct=underexposure_max_pct,
        )
        if result is None:
            records.append(
                {
                    "filename": Path(str(row[path_column])).name,
                    "focus": None,
                    "overexposure_pct": None,
                    "underexposure_pct": None,
                    "passed": False,
                }
            )
        else:
            records.append(result.to_dict())

    qc_df = pd.DataFrame(records)
    out = df.copy().reset_index(drop=True)
    for col in ["focus", "overexposure_pct", "underexposure_pct"]:
        out[col] = qc_df[col]
    out["qc_passed"] = qc_df["passed"]
    return out


def run_pipeline(
    csv_path: Path,
    output_dir: Path,
    config_path: Optional[Path] = None,
) -> dict:
    """Ejecuta el pipeline completo de OE1.

    Args:
        csv_path: ruta al metadata.csv de CP-AnemiC.
        output_dir: carpeta de salida (data/processed/).
        config_path: ruta al config.yaml; si None usa el default.

    Returns:
        Dict con resumen (rutas de archivos generados, estadisticas).
    """
    cfg = load_config(config_path) if config_path else load_config()
    seed = int(cfg["reproducibility"]["seed"])
    fix_seeds(seed)

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Cargando metadata desde {csv_path}")
    meta = load_metadata(csv_path)
    print(f"      Total: {meta.n_total}")
    print(f"      Distribucion clases: {meta.class_distribution}")
    print(f"      Distribucion genero: {meta.gender_distribution}")
    print(f"      Edad: {meta.age_stats}")

    print(f"\n[2/4] Quality control")
    qc_thresholds = cfg["preprocessing"]["quality_thresholds"]
    df_qc = run_quality_control(
        meta.df,
        laplacian_min=qc_thresholds["laplacian_min"],
        overexposure_max_pct=qc_thresholds["overexposure_max_pct"],
        underexposure_max_pct=qc_thresholds["underexposure_max_pct"],
    )
    n_passed = int(df_qc["qc_passed"].sum())
    print(f"      Imagenes aprobadas QC: {n_passed} / {len(df_qc)}")

    qc_report_path = output_dir / "quality_report.csv"
    df_qc.to_csv(qc_report_path, index=False)
    print(f"      Reporte guardado: {qc_report_path}")

    print(f"\n[3/4] Particion estratificada 70/15/15 (seed={seed})")
    part_cfg = cfg["preprocessing"]["partition"]
    df_for_split = df_qc[df_qc["qc_passed"]].copy()
    partition = stratified_split(
        df_for_split,
        stratify_columns=tuple(part_cfg["stratify_by"]) + ("age_bin",),
        train_pct=part_cfg["train_pct"],
        val_pct=part_cfg["val_pct"],
        test_pct=part_cfg["test_pct"],
        seed=seed,
    )
    verify_no_leak(partition)
    print(f"      Train: {len(partition.train_idx)}")
    print(f"      Val:   {len(partition.val_idx)}")
    print(f"      Test:  {len(partition.test_idx)}")
    print(f"      Estratificado por: {partition.stratify_columns}")

    print(f"\n[4/4] Guardando partition.json")
    partition_path = output_dir / "partition.json"
    save_partition(partition, partition_path)
    print(f"      Particion guardada: {partition_path}")

    summary = {
        "csv_path": str(csv_path),
        "output_dir": str(output_dir),
        "n_total": meta.n_total,
        "n_qc_passed": n_passed,
        "n_train": len(partition.train_idx),
        "n_val": len(partition.val_idx),
        "n_test": len(partition.test_idx),
        "stratify_columns": partition.stratify_columns,
        "seed": seed,
        "files": {
            "quality_report": str(qc_report_path),
            "partition": str(partition_path),
        },
    }
    summary_path = output_dir / "preprocessing_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"      Resumen: {summary_path}")

    return summary


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="OE1 pipeline de preprocesamiento CP-AnemiC")
    parser.add_argument("--csv", type=Path, required=True, help="Ruta a metadata.csv")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/processed"),
        help="Carpeta de salida",
    )
    parser.add_argument("--config", type=Path, default=None, help="Ruta a config.yaml")
    args = parser.parse_args(argv)

    try:
        summary = run_pipeline(args.csv, args.output_dir, args.config)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print("\nOE1 completado.")
    print(f"Siguiente: tag v0.1-OE1 y comenzar OE2.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
