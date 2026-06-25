"""Control de calidad de imagenes conjuntivales.

Filtros aplicados (Fuentes-Beingolea et al. 2025):
    - Varianza del Laplaciano >= 100 (enfoque)
    - Sobreexposicion <= 5% de pixeles (V > 250 en HSV)
    - Subexposicion <= 10% de pixeles (V < 20 en HSV)

El area conjuntival minima (>= 15%) se valida en una etapa posterior
con la segmentacion (Kasiviswanathan 2020), no aqui.

Los umbrales son los declarados en config.yaml -> preprocessing.quality_thresholds.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Optional

import cv2
import numpy as np


# Umbrales por defecto (deben coincidir con config.yaml)
DEFAULT_LAPLACIAN_MIN: float = 100.0
DEFAULT_OVEREXPOSURE_MAX_PCT: float = 5.0
DEFAULT_UNDEREXPOSURE_MAX_PCT: float = 10.0
DEFAULT_OVEREXPOSED_VALUE: int = 250
DEFAULT_UNDEREXPOSED_VALUE: int = 20


@dataclass(frozen=True)
class QualityMetrics:
    """Metricas de calidad calculadas sobre una imagen.

    Attributes:
        filename: nombre del archivo (sin path).
        focus: varianza del Laplaciano sobre la imagen en grises.
        overexposure_pct: % de pixeles con V > overexposed_value.
        underexposure_pct: % de pixeles con V < underexposed_value.
        passed: True si cumple los tres criterios.
    """

    filename: str
    focus: float
    overexposure_pct: float
    underexposure_pct: float
    passed: bool

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def laplacian_variance(image_bgr: np.ndarray) -> float:
    """Varianza del Laplaciano como proxy de enfoque.

    Valores altos = imagen nitida. Valores bajos = imagen desenfocada/borrosa.

    Args:
        image_bgr: imagen como np.ndarray BGR (formato OpenCV).

    Returns:
        Varianza del Laplaciano (escalar).

    Raises:
        TypeError: si image_bgr no es un ndarray.
        ValueError: si la imagen no tiene 2 o 3 canales.
    """
    if not isinstance(image_bgr, np.ndarray):
        raise TypeError(f"Esperaba np.ndarray, recibido {type(image_bgr)}")
    if image_bgr.ndim == 2:
        gray = image_bgr
    elif image_bgr.ndim == 3 and image_bgr.shape[2] in (3, 4):
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    else:
        raise ValueError(f"Forma de imagen no soportada: {image_bgr.shape}")
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def overexposure_pct(
    image_bgr: np.ndarray,
    threshold: int = DEFAULT_OVEREXPOSED_VALUE,
) -> float:
    """Porcentaje de pixeles sobreexpuestos en canal V (HSV).

    Args:
        image_bgr: imagen BGR.
        threshold: valor V por encima del cual el pixel se considera sobreexpuesto.

    Returns:
        Porcentaje [0, 100].
    """
    if image_bgr.ndim != 3:
        raise ValueError("Se requiere imagen color BGR para HSV.")
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2]
    return float(np.mean(v > threshold) * 100.0)


def underexposure_pct(
    image_bgr: np.ndarray,
    threshold: int = DEFAULT_UNDEREXPOSED_VALUE,
) -> float:
    """Porcentaje de pixeles subexpuestos en canal V (HSV)."""
    if image_bgr.ndim != 3:
        raise ValueError("Se requiere imagen color BGR para HSV.")
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2]
    return float(np.mean(v < threshold) * 100.0)


def assess_quality(
    image_bgr: np.ndarray,
    filename: str = "",
    laplacian_min: float = DEFAULT_LAPLACIAN_MIN,
    overexposure_max_pct: float = DEFAULT_OVEREXPOSURE_MAX_PCT,
    underexposure_max_pct: float = DEFAULT_UNDEREXPOSURE_MAX_PCT,
) -> QualityMetrics:
    """Aplica los tres filtros de calidad y devuelve metricas + veredicto.

    Args:
        image_bgr: imagen BGR.
        filename: nombre del archivo (para trazabilidad).
        laplacian_min: umbral minimo de enfoque.
        overexposure_max_pct: umbral maximo de sobreexposicion.
        underexposure_max_pct: umbral maximo de subexposicion.

    Returns:
        QualityMetrics con metricas y campo passed.
    """
    focus = laplacian_variance(image_bgr)
    over = overexposure_pct(image_bgr)
    under = underexposure_pct(image_bgr)
    passed = (
        focus >= laplacian_min
        and over <= overexposure_max_pct
        and under <= underexposure_max_pct
    )
    return QualityMetrics(
        filename=filename,
        focus=focus,
        overexposure_pct=over,
        underexposure_pct=under,
        passed=passed,
    )


def assess_quality_from_path(
    image_path: Path | str,
    **thresholds: float,
) -> Optional[QualityMetrics]:
    """Carga una imagen desde disco y la evalua.

    Args:
        image_path: ruta al archivo de imagen.
        **thresholds: kwargs pasados a assess_quality.

    Returns:
        QualityMetrics o None si la imagen no se pudo leer.
    """
    p = Path(image_path)
    img = cv2.imread(str(p), cv2.IMREAD_COLOR)
    if img is None:
        return None
    return assess_quality(img, filename=p.name, **thresholds)
