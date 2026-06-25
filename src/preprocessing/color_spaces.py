"""Conversion entre espacios de color RGB / HSV / L*a*b*.

H1 del PPI: comparar el rendimiento de la CNN sobre los tres espacios.
Fuentes-Beingolea et al. (2025) reportan que L*a*b* mejora preprocesamiento
en conjuntiva.

Importante: OpenCV usa BGR internamente, no RGB. Las funciones aqui
estandarizan la convencion a RGB para alinear con el modelo (TF).

Notas tecnicas:
    - cv2.imread devuelve BGR.
    - cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB) -> RGB.
    - cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV) -> HSV con H [0,179], S/V [0,255].
    - cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB) -> L*a*b* con L [0,255], a*/b* [0,255].
"""
from __future__ import annotations

from enum import Enum
from typing import Dict, Tuple

import cv2
import numpy as np


class ColorSpace(str, Enum):
    """Espacios de color soportados."""

    RGB = "rgb"
    HSV = "hsv"
    LAB = "lab"


def bgr_to_rgb(image_bgr: np.ndarray) -> np.ndarray:
    """Convierte BGR (OpenCV) a RGB (estandar TensorFlow)."""
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)


def rgb_to_bgr(image_rgb: np.ndarray) -> np.ndarray:
    """Convierte RGB a BGR (formato OpenCV)."""
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)


def to_color_space(image_rgb: np.ndarray, space: ColorSpace) -> np.ndarray:
    """Convierte una imagen RGB al espacio de color solicitado.

    Args:
        image_rgb: imagen RGB uint8 de shape (H, W, 3).
        space: ColorSpace destino.

    Returns:
        Imagen en el espacio destino, mismo shape.

    Raises:
        ValueError: si la imagen no es RGB 3-canal o el espacio no es soportado.
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError(
            f"Se esperaba imagen RGB (H, W, 3); recibido {image_rgb.shape}"
        )

    if space == ColorSpace.RGB:
        return image_rgb.copy()
    if space == ColorSpace.HSV:
        return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)
    if space == ColorSpace.LAB:
        return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB)

    raise ValueError(f"Espacio de color no soportado: {space}")


def all_color_spaces(image_rgb: np.ndarray) -> Dict[str, np.ndarray]:
    """Devuelve la imagen en los 3 espacios de color del estudio (H1).

    Returns:
        Dict con keys 'rgb', 'hsv', 'lab' y arrays uint8 (H, W, 3).
    """
    return {
        ColorSpace.RGB.value: to_color_space(image_rgb, ColorSpace.RGB),
        ColorSpace.HSV.value: to_color_space(image_rgb, ColorSpace.HSV),
        ColorSpace.LAB.value: to_color_space(image_rgb, ColorSpace.LAB),
    }


def normalize_to_unit(image: np.ndarray, dtype: np.dtype = np.float32) -> np.ndarray:
    """Normaliza valores [0, 255] -> [0.0, 1.0].

    NO usar para INT8 inference (TFLite recibe uint8 directamente).
    Solo para entrenamiento FP32/FP16.

    Args:
        image: imagen uint8.
        dtype: tipo de retorno (float32 por defecto).

    Returns:
        Imagen normalizada en [0, 1].
    """
    if image.dtype != np.uint8:
        raise ValueError(f"Se esperaba uint8; recibido {image.dtype}")
    return (image.astype(dtype) / 255.0).astype(dtype)


def apply_clahe(image_rgb: np.ndarray, clip_limit: float = 2.0, tile_size: int = 8) -> np.ndarray:
    """Aplica CLAHE (Contrast Limited Adaptive Histogram Equalization) al canal L de L*a*b*.

    Fuentes-Beingolea 2025: CLAHE robusto a iluminacion en conjuntiva.

    Args:
        image_rgb: imagen RGB uint8 (H, W, 3).
        clip_limit: limite de contraste.
        tile_size: tamano de la grilla.

    Returns:
        Imagen RGB con CLAHE aplicado en L; igual shape y dtype.
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError("Se esperaba imagen RGB (H, W, 3).")

    lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)

    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_size, tile_size))
    l_clahe = clahe.apply(l_channel)

    lab_clahe = cv2.merge((l_clahe, a_channel, b_channel))
    return cv2.cvtColor(lab_clahe, cv2.COLOR_LAB2RGB)


def gray_world_white_balance(image_rgb: np.ndarray) -> np.ndarray:
    """Balance de blancos gray-world.

    Asume que la media del canal de luminancia deberia ser gris neutro.
    Util para mitigar variaciones de iluminacion entre dispositivos.

    Args:
        image_rgb: imagen RGB uint8 (H, W, 3).

    Returns:
        Imagen RGB con balance de blancos aplicado.
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError("Se esperaba imagen RGB (H, W, 3).")

    result = image_rgb.astype(np.float32)
    means: Tuple[float, float, float] = (
        result[:, :, 0].mean(),
        result[:, :, 1].mean(),
        result[:, :, 2].mean(),
    )
    mean_gray = float(np.mean(means))
    for i in range(3):
        if means[i] > 0:
            result[:, :, i] = result[:, :, i] * (mean_gray / means[i])
    return np.clip(result, 0, 255).astype(np.uint8)


def resize_to_model_input(
    image: np.ndarray, target_size: Tuple[int, int] = (224, 224)
) -> np.ndarray:
    """Redimensiona la imagen al tamano de entrada del modelo (224x224).

    Usa interpolacion bilineal (cv2.INTER_LINEAR) por defecto.

    NOTA: en Android Kotlin, Bitmap.createScaledBitmap usa NEAREST por defecto.
    Configurar el filter=true en Bitmap.createScaledBitmap para alinear con bilineal.
    Este detalle es CRITICO para el contrato Python <-> Kotlin (ADR 0004 documenta).
    """
    h, w = target_size
    return cv2.resize(image, (w, h), interpolation=cv2.INTER_LINEAR)
