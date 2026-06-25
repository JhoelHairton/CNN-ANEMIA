"""Carga y validacion del CSV de metadatos del dataset CP-AnemiC.

Esquema esperado del CSV (segun Appiahene et al. 2023):
    - image_path: ruta relativa a la imagen JPG
    - hb: hemoglobina en g/dL (float)
    - age_months: edad en meses (int, 6-59)
    - gender: M / F (categorica)
    - anemia: 0 (no anemia) / 1 (anemia) - segun cutoff OMS

Si el dataset descargado tiene nombres de columnas distintos, ajustar
el mapeo en `_COLUMN_ALIASES` SIN romper el contrato downstream.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# Mapeo de nombres de columna alternativos -> nombres canonicos
_COLUMN_ALIASES: Dict[str, List[str]] = {
    "image_path": ["image_path", "filename", "image", "file", "path"],
    "hb": ["hb", "hemoglobin", "hemoglobina", "hgb"],
    "age_months": ["age_months", "age", "edad_meses", "age_m"],
    "gender": ["gender", "sex", "sexo", "genero"],
    "anemia": ["anemia", "label", "class", "target", "diagnosis"],
}

# Bins de edad para estratificacion (4 grupos)
# Rango real del CP-AnemiC: 6-60 meses (no 6-59 como dice el paper original)
AGE_BINS_EDGES: Tuple[int, ...] = (6, 18, 30, 42, 61)
AGE_BINS_LABELS: Tuple[str, ...] = ("6-17m", "18-29m", "30-41m", "42-60m")


@dataclass(frozen=True)
class DatasetMetadata:
    """Metadatos validados del dataset CP-AnemiC.

    Attributes:
        df: DataFrame con columnas canonicas (image_path, hb, age_months, gender, anemia).
        root: ruta absoluta a la carpeta raiz del dataset.
        n_total: total de filas.
        class_distribution: {0: n_no_anemia, 1: n_anemia}.
        gender_distribution: {"M": n, "F": n}.
        age_stats: dict con min, max, mean, median.
    """

    df: pd.DataFrame
    root: Path
    n_total: int
    class_distribution: Dict[int, int]
    gender_distribution: Dict[str, int]
    age_stats: Dict[str, float]


def _normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Renombra columnas alternativas al nombre canonico (in-place safe)."""
    rename_map: Dict[str, str] = {}
    cols_lower = {c.lower().strip(): c for c in df.columns}
    for canonical, aliases in _COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in cols_lower:
                rename_map[cols_lower[alias]] = canonical
                break
    return df.rename(columns=rename_map)


def _normalize_gender(value: object) -> str:
    """Normaliza valores de genero a 'M' o 'F'."""
    if pd.isna(value):
        return ""
    s = str(value).strip().upper()
    if s in {"M", "MALE", "MASCULINO", "1", "BOY", "VARON"}:
        return "M"
    if s in {"F", "FEMALE", "FEMENINO", "0", "GIRL", "MUJER"}:
        return "F"
    return s[:1] if s else ""


def _normalize_anemia(value: object) -> int:
    """Normaliza valores de anemia a 0 (no) / 1 (si)."""
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)) and not pd.isna(value):
        return int(value)
    s = str(value).strip().lower() if not pd.isna(value) else ""
    if s in {"1", "yes", "si", "sí", "anemic", "anemia", "true", "positive"}:
        return 1
    if s in {"0", "no", "non-anemic", "no_anemia", "false", "negative", "control"}:
        return 0
    raise ValueError(f"Valor de anemia no reconocido: {value!r}")


def load_metadata(
    csv_path: Path | str,
    images_root: Optional[Path | str] = None,
    strict: bool = True,
) -> DatasetMetadata:
    """Carga el CSV de metadatos del CP-AnemiC y valida el esquema.

    Args:
        csv_path: ruta al metadata.csv.
        images_root: carpeta donde estan las imagenes. Si None, se infiere
            como la carpeta padre del csv_path.
        strict: si True, lanza ValueError si faltan columnas; si False,
            tolera columnas faltantes (devuelve NaN).

    Returns:
        DatasetMetadata con DataFrame normalizado.

    Raises:
        FileNotFoundError: si csv_path no existe.
        ValueError: si strict=True y faltan columnas canonicas.
    """
    csv_p = Path(csv_path)
    if not csv_p.exists():
        raise FileNotFoundError(f"CSV no encontrado: {csv_p}")

    root = Path(images_root) if images_root else csv_p.parent

    df = pd.read_csv(csv_p)
    df = _normalize_column_names(df)

    required = {"image_path", "anemia"}
    optional = {"hb", "age_months", "gender"}
    missing_required = required - set(df.columns)
    if missing_required and strict:
        raise ValueError(
            f"Columnas requeridas faltantes en {csv_p.name}: {missing_required}. "
            f"Disponibles: {list(df.columns)}"
        )

    # Normalizar tipos
    if "gender" in df.columns:
        df["gender"] = df["gender"].map(_normalize_gender)
    if "anemia" in df.columns:
        df["anemia"] = df["anemia"].map(_normalize_anemia).astype(int)
    if "age_months" in df.columns:
        df["age_months"] = pd.to_numeric(df["age_months"], errors="coerce").astype("Int64")
    if "hb" in df.columns:
        df["hb"] = pd.to_numeric(df["hb"], errors="coerce")

    # Construir ruta absoluta a las imagenes
    if "image_path" in df.columns:
        df["image_path_abs"] = df["image_path"].apply(
            lambda p: str((root / p).resolve()) if isinstance(p, str) else p
        )

    # Estadisticas
    class_dist: Dict[int, int] = (
        df["anemia"].value_counts().to_dict() if "anemia" in df.columns else {}
    )
    gender_dist: Dict[str, int] = (
        df["gender"].value_counts().to_dict() if "gender" in df.columns else {}
    )
    age_stats: Dict[str, float] = {}
    if "age_months" in df.columns:
        s = df["age_months"].dropna()
        if len(s) > 0:
            age_stats = {
                "min": float(s.min()),
                "max": float(s.max()),
                "mean": float(s.mean()),
                "median": float(s.median()),
                "std": float(s.std()),
            }

    return DatasetMetadata(
        df=df,
        root=root.resolve(),
        n_total=len(df),
        class_distribution={int(k): int(v) for k, v in class_dist.items()},
        gender_distribution={str(k): int(v) for k, v in gender_dist.items()},
        age_stats=age_stats,
    )


def age_bin(months: int | float, edges: Tuple[int, ...] = AGE_BINS_EDGES) -> str:
    """Categoriza edad en meses a uno de los bins definidos.

    Bins por defecto:
        6-17m, 18-29m, 30-41m, 42-59m

    Args:
        months: edad en meses.
        edges: limites de los bins (debe tener len(labels)+1 elementos).

    Returns:
        Etiqueta del bin como string.

    Raises:
        ValueError: si months esta fuera de rango [edges[0], edges[-1]).
    """
    if pd.isna(months):
        return "unknown"
    m = float(months)
    if m < edges[0] or m >= edges[-1]:
        # Permitir el limite superior inclusivo del ultimo bin
        if m == edges[-1] - 1:
            return AGE_BINS_LABELS[-1]
        raise ValueError(
            f"Edad {m} fuera de rango [{edges[0]}, {edges[-1]}). "
            "Verifica metadata CP-AnemiC."
        )
    for i in range(len(edges) - 1):
        if edges[i] <= m < edges[i + 1]:
            return AGE_BINS_LABELS[i]
    return AGE_BINS_LABELS[-1]
