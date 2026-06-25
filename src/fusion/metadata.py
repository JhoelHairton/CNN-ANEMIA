"""Preparacion de metadatos clinicos para la fusion tardia (OE3).

Contrato de metadata (ADR 0012/Ruta B): 3 dimensiones cuando estan ambas covariables
    [edad_zscore, genero_M, genero_F]

Configuraciones de ablacion:
    A0: sin metadata (0 dims)        -> modelo solo imagen
    A1: solo edad (1 dim)            -> [edad_zscore]
    A2: solo genero (2 dims)         -> [genero_M, genero_F]
    A3: edad + genero (3 dims)       -> [edad_zscore, genero_M, genero_F]

CRITICO (contrato Python <-> Kotlin, ADR 0004): el mean/std de la edad se calcula
SOBRE EL TRAIN SET y se guarda en metadata_contract.json. Android debe usar EXACTAMENTE
esos valores para el Z-score (NO recalcular), o las predicciones divergiran.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


# Configuraciones de ablacion: (use_age, use_gender)
ABLATION_CONFIGS: Dict[str, Tuple[bool, bool]] = {
    "A0": (False, False),  # solo imagen (baseline puro)
    "A1": (True, False),   # imagen + edad
    "A2": (False, True),   # imagen + genero
    "A3": (True, True),    # imagen + edad + genero
}


@dataclass(frozen=True)
class MetadataStats:
    """Estadisticas del train set para normalizar metadata (contrato con Kotlin)."""

    age_mean: float
    age_std: float
    gender_categories: List[str] = field(default_factory=lambda: ["M", "F"])

    def to_dict(self) -> Dict[str, object]:
        return {
            "age_mean": self.age_mean,
            "age_std": self.age_std,
            "gender_categories": self.gender_categories,
            "encoding": {
                "age": "zscore = (age_months - age_mean) / age_std",
                "gender": "one-hot [M, F]",
                "note": "Android DEBE usar estos mean/std exactos (ADR 0004).",
            },
        }


def metadata_dims(config: str) -> int:
    """Devuelve la dimension del vector de metadata para una config A0-A3."""
    if config not in ABLATION_CONFIGS:
        raise ValueError(f"Config invalida: {config}. Usar {list(ABLATION_CONFIGS)}")
    use_age, use_gender = ABLATION_CONFIGS[config]
    return (1 if use_age else 0) + (2 if use_gender else 0)


def compute_metadata_stats(df: pd.DataFrame, train_paths: List[str]) -> MetadataStats:
    """Calcula mean/std de la edad SOBRE EL TRAIN SET (no todo el dataset).

    Args:
        df: metadata con columnas image_path, age_months, gender.
        train_paths: rutas (image_path relativas) del split de train.

    Returns:
        MetadataStats con age_mean, age_std.
    """
    train_df = df[df["image_path"].isin(train_paths)]
    if "age_months" not in train_df.columns:
        raise ValueError("Falta columna age_months en metadata.")
    ages = train_df["age_months"].dropna().astype(float)
    if len(ages) == 0:
        raise ValueError("No hay edades validas en el train set.")
    return MetadataStats(
        age_mean=round(float(ages.mean()), 6),
        age_std=round(float(ages.std(ddof=0)) or 1.0, 6),  # evitar div/0
    )


def build_metadata_vector(
    age_months: float,
    gender: str,
    config: str,
    stats: MetadataStats,
) -> np.ndarray:
    """Construye el vector de metadata para una fila segun la config A0-A3.

    Args:
        age_months: edad del paciente en meses.
        gender: 'M' o 'F'.
        config: A0 / A1 / A2 / A3.
        stats: MetadataStats del train (para Z-score).

    Returns:
        np.ndarray de dimension metadata_dims(config). Para A0 devuelve array vacio.
    """
    use_age, use_gender = ABLATION_CONFIGS[config]
    parts: List[float] = []

    if use_age:
        if pd.isna(age_months):
            age_z = 0.0  # imputacion neutra para edad faltante
        else:
            age_z = (float(age_months) - stats.age_mean) / stats.age_std
        parts.append(age_z)

    if use_gender:
        g = str(gender).strip().upper()
        parts.append(1.0 if g == "M" else 0.0)  # genero_M
        parts.append(1.0 if g == "F" else 0.0)  # genero_F

    return np.array(parts, dtype=np.float32)


def build_metadata_matrix(
    df: pd.DataFrame,
    paths: List[str],
    config: str,
    stats: MetadataStats,
    path_column: str = "image_path",
) -> np.ndarray:
    """Construye la matriz de metadata (N, dims) para una lista de paths.

    El orden de las filas coincide con el orden de `paths`.
    """
    df_indexed = df.set_index(path_column)
    rows: List[np.ndarray] = []
    for p in paths:
        r = df_indexed.loc[p]
        vec = build_metadata_vector(
            age_months=r.get("age_months", np.nan),
            gender=r.get("gender", ""),
            config=config,
            stats=stats,
        )
        rows.append(vec)
    dims = metadata_dims(config)
    if dims == 0:
        return np.zeros((len(paths), 0), dtype=np.float32)
    return np.stack(rows, axis=0)


def save_metadata_contract(stats: MetadataStats, output_path: Path | str) -> Path:
    """Guarda el contrato de metadata (mean/std + encoding) para Kotlin."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(stats.to_dict(), indent=2), encoding="utf-8")
    return out
