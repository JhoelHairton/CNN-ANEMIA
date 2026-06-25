"""Particion estratificada 70/15/15 del dataset CP-AnemiC.

Bug corregido respecto a la version preliminar:
    - El codigo original usaba X_temp.index sobre np.ndarray (no tiene .index)
      por lo que la segunda particion NO estratificaba por genero. Bug detectado
      en la auditoria de Ruta B.
    - Solucion: trabajar con INDICES de pandas, no con paths como arrays.

Estratificacion final por:
    - anemia (0/1)
    - age_bin (4 categorias)
    - gender (M/F)

Con seed=42 (reproducibilidad bit-exact, PPI sec 11).

Salida:
    partition.json con listas de paths para train / val / test.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from src.preprocessing.dataset import age_bin
from src.utils import SEED


@dataclass(frozen=True)
class PartitionResult:
    """Resultado de la particion estratificada.

    Attributes:
        train_idx: indices del DataFrame para train (lista, no array).
        val_idx: indices del DataFrame para val.
        test_idx: indices del DataFrame para test.
        train_paths: rutas de imagen para train.
        val_paths: rutas de imagen para val.
        test_paths: rutas de imagen para test.
        class_distribution_per_split: diccionario {split: {clase: n}}.
        seed: semilla usada.
        stratify_columns: columnas usadas en la estratificacion.
    """

    train_idx: List[int]
    val_idx: List[int]
    test_idx: List[int]
    train_paths: List[str]
    val_paths: List[str]
    test_paths: List[str]
    class_distribution_per_split: Dict[str, Dict[int, int]]
    seed: int
    stratify_columns: List[str]


def _build_stratify_label(df: pd.DataFrame, columns: List[str]) -> pd.Series:
    """Construye una etiqueta categorica concatenada para estratificar.

    Ejemplo: ('1', '12-23m', 'M') -> '1__12-23m__M'.
    """
    parts: List[pd.Series] = []
    for col in columns:
        if col not in df.columns:
            raise ValueError(f"Columna '{col}' no encontrada en DataFrame.")
        parts.append(df[col].astype(str))
    if len(parts) == 1:
        return parts[0]
    return parts[0].str.cat(parts[1:], sep="__")


def _ensure_age_bin_column(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega columna 'age_bin' si no existe (in-place safe)."""
    if "age_bin" in df.columns:
        return df
    if "age_months" not in df.columns:
        return df  # sin edad, no se puede binar
    df = df.copy()
    df["age_bin"] = df["age_months"].apply(lambda m: age_bin(m) if pd.notna(m) else "unknown")
    return df


def stratified_split(
    df: pd.DataFrame,
    stratify_columns: Tuple[str, ...] = ("anemia", "age_bin", "gender"),
    train_pct: float = 0.70,
    val_pct: float = 0.15,
    test_pct: float = 0.15,
    seed: int = SEED,
    path_column: str = "image_path",
) -> PartitionResult:
    """Particiona el DataFrame en 70/15/15 estratificado.

    Args:
        df: DataFrame con metadatos del dataset.
        stratify_columns: columnas a usar para estratificacion.
        train_pct, val_pct, test_pct: proporciones (deben sumar 1.0).
        seed: semilla de aleatoriedad.
        path_column: nombre de la columna con la ruta de la imagen.

    Returns:
        PartitionResult con indices y paths por split.

    Raises:
        ValueError: si las proporciones no suman 1.0 o si faltan columnas.
    """
    total = train_pct + val_pct + test_pct
    if not np.isclose(total, 1.0, atol=1e-3):
        raise ValueError(f"Proporciones no suman 1.0: {total}")

    if path_column not in df.columns:
        raise ValueError(f"Columna '{path_column}' no encontrada.")

    df = _ensure_age_bin_column(df).reset_index(drop=True)

    # Construir etiqueta de estratificacion compuesta
    available_strat = [c for c in stratify_columns if c in df.columns]
    if not available_strat:
        raise ValueError(
            "Ninguna columna de estratificacion disponible. "
            f"Solicitadas: {stratify_columns}. Disponibles: {list(df.columns)}"
        )
    strat_full = _build_stratify_label(df, available_strat)

    # Filtrar estratos con menos de 3 muestras (sklearn falla con < 2)
    strat_counts = strat_full.value_counts()
    rare_strata = strat_counts[strat_counts < 3].index.tolist()
    if rare_strata:
        # Colapsar a clases con > 2 muestras: fusionar al estrato con genero "_"
        df = df.copy()
        strat_full = strat_full.where(~strat_full.isin(rare_strata), other="_rare_")

    indices = df.index.to_numpy()

    # Primer split: train vs (val + test)
    train_idx, temp_idx = train_test_split(
        indices,
        test_size=(val_pct + test_pct),
        stratify=strat_full.loc[indices].values,
        random_state=seed,
    )

    # Segundo split: val vs test
    # CRITICO (fix del bug): usar strat_full.loc[temp_idx] correctamente
    relative_test_size = test_pct / (val_pct + test_pct)
    val_idx, test_idx = train_test_split(
        temp_idx,
        test_size=relative_test_size,
        stratify=strat_full.loc[temp_idx].values,
        random_state=seed,
    )

    # Convertir a listas (json-serializables)
    train_list = sorted(int(i) for i in train_idx)
    val_list = sorted(int(i) for i in val_idx)
    test_list = sorted(int(i) for i in test_idx)

    train_paths = df.loc[train_list, path_column].astype(str).tolist()
    val_paths = df.loc[val_list, path_column].astype(str).tolist()
    test_paths = df.loc[test_list, path_column].astype(str).tolist()

    # Distribucion de clases por split (para verificacion)
    class_dist: Dict[str, Dict[int, int]] = {}
    if "anemia" in df.columns:
        for split_name, split_idx in [("train", train_list), ("val", val_list), ("test", test_list)]:
            counts = df.loc[split_idx, "anemia"].value_counts().to_dict()
            class_dist[split_name] = {int(k): int(v) for k, v in counts.items()}

    return PartitionResult(
        train_idx=train_list,
        val_idx=val_list,
        test_idx=test_list,
        train_paths=train_paths,
        val_paths=val_paths,
        test_paths=test_paths,
        class_distribution_per_split=class_dist,
        seed=seed,
        stratify_columns=list(available_strat),
    )


def save_partition(partition: PartitionResult, output_path: Path | str) -> Path:
    """Guarda PartitionResult como JSON.

    Estructura del JSON:
        {
          "train": [paths...],
          "val":   [paths...],
          "test":  [paths...],
          "train_idx": [int...],
          "val_idx":   [int...],
          "test_idx":  [int...],
          "metadata": {
            "seed": 42,
            "stratify_columns": [...],
            "class_distribution_per_split": {...}
          }
        }
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "train": partition.train_paths,
        "val": partition.val_paths,
        "test": partition.test_paths,
        "train_idx": partition.train_idx,
        "val_idx": partition.val_idx,
        "test_idx": partition.test_idx,
        "metadata": {
            "seed": partition.seed,
            "stratify_columns": partition.stratify_columns,
            "class_distribution_per_split": {
                k: {str(c): n for c, n in v.items()}
                for k, v in partition.class_distribution_per_split.items()
            },
        },
    }
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return out


def load_partition(input_path: Path | str) -> Dict[str, object]:
    """Carga un partition.json. Devuelve dict raw (no PartitionResult)."""
    p = Path(input_path)
    if not p.exists():
        raise FileNotFoundError(f"partition.json no encontrado: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def verify_no_leak(partition: PartitionResult) -> None:
    """Verifica que no haya solapamiento entre splits.

    Raises:
        ValueError: si hay leak.
    """
    train = set(partition.train_idx)
    val = set(partition.val_idx)
    test = set(partition.test_idx)
    overlaps = {
        "train_val": train & val,
        "train_test": train & test,
        "val_test": val & test,
    }
    bad = {k: v for k, v in overlaps.items() if v}
    if bad:
        raise ValueError(f"Solapamiento entre splits: {bad}")
