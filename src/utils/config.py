"""Cargador del config.yaml global.

Permite hiperparametros versionados (PPI sec 11, ADR 0001).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.yaml"


def load_config(path: Path | str | None = None) -> Dict[str, Any]:
    """Carga el config.yaml del proyecto.

    Args:
        path: ruta al config.yaml. Por defecto usa la raiz del repo.

    Returns:
        Diccionario con la configuracion parseada.
    """
    cfg_path = Path(path) if path else _DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        raise FileNotFoundError(f"config.yaml no encontrado en {cfg_path}")
    with cfg_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)
