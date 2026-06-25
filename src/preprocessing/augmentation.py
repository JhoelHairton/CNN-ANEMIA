"""Augmentacion de datos para el train set.

NOTA (ADR 0016): este modulo NO se conecta a los runs principales (OE2/OE3/OE8): run.py y
ablation.py llaman a build_dataset SIN augment_fn, por decision deliberada (comparacion justa +
transfer learning). Queda disponible y probado como TRABAJO FUTURO; activarlo exigiria re-validar.

REGLA CRITICA: NO aplicar augmentaciones que alteren el color
(hue, saturation, brillo extremo, JPEG compression, channel shuffle).
Justificacion: la palidez conjuntival es el SENAL principal del modelo;
alterarla introduciria leak de informacion.

Augmentaciones permitidas (Howard 2019, practica estandar en imagen medica):
    - Rotacion <= +/- 10 grados (no 90 ni mayor; mantiene orientacion anatomica)
    - Flip horizontal (la conjuntiva izquierda y derecha son intercambiables)
    - Brillo +/- 10% (variacion menor de iluminacion ambiental)
    - Contraste +/- 10%
    - Crop aleatorio leve (perder un poco de borde no es problema)

NO permitidas:
    - Cambio de hue / saturation (afectan color de la conjuntiva)
    - Random color jitter agresivo
    - Mixup / CutMix (mezcla pacientes; inviable clinicamente)
    - Flip vertical (no es realista para conjuntiva inferior)
"""
from __future__ import annotations

from typing import Tuple

import tensorflow as tf  # type: ignore

from src.utils import SEED


def build_augmentation_pipeline(
    rotation_deg: float = 10.0,
    flip_horizontal: bool = True,
    brightness_delta: float = 0.1,
    contrast_factor: float = 0.1,
    seed: int = SEED,
) -> tf.keras.Sequential:
    """Construye un keras.Sequential de capas de augmentacion seguras.

    Se aplican SOLO en entrenamiento (controlado por training=True/False).

    Args:
        rotation_deg: grados maximos de rotacion. Default 10.
        flip_horizontal: si True, aplica RandomFlip horizontal.
        brightness_delta: delta de brillo [0, 1]. Default 0.1.
        contrast_factor: factor de contraste [0, 1]. Default 0.1.
        seed: semilla.

    Returns:
        keras.Sequential con las capas configuradas.

    Raises:
        ValueError: si rotation_deg > 15 (mas y se distorsiona la anatomia).
    """
    if rotation_deg > 15.0:
        raise ValueError(
            f"rotation_deg={rotation_deg} excede el limite de 15 grados; "
            "mas rotacion afecta la orientacion anatomica de la conjuntiva."
        )

    layers = []
    if flip_horizontal:
        layers.append(tf.keras.layers.RandomFlip(mode="horizontal", seed=seed))

    if rotation_deg > 0:
        # tf usa fraccion de 2*pi; convertir grados a fraccion
        factor = rotation_deg / 360.0
        layers.append(tf.keras.layers.RandomRotation(factor=factor, fill_mode="reflect", seed=seed))

    if brightness_delta > 0:
        layers.append(tf.keras.layers.RandomBrightness(factor=brightness_delta, seed=seed))

    if contrast_factor > 0:
        layers.append(tf.keras.layers.RandomContrast(factor=contrast_factor, seed=seed))

    return tf.keras.Sequential(layers, name="safe_augmentation")


def apply_augmentation_batch(
    batch: tf.Tensor, augmenter: tf.keras.Sequential, training: bool = True
) -> tf.Tensor:
    """Aplica augmentacion a un batch de imagenes solo si training=True."""
    return augmenter(batch, training=training)


# Lista canonica de augmentaciones PROHIBIDAS (para validacion semantica)
FORBIDDEN_AUGMENTATIONS: Tuple[str, ...] = (
    "RandomHue",
    "RandomSaturation",
    "RandomColorJitter",
    "RandomColorDegeneration",
    "CutMix",
    "MixUp",
    "ChannelShuffle",
)


def validate_augmenter(augmenter: tf.keras.Sequential) -> None:
    """Verifica que el augmenter NO contenga capas prohibidas.

    Llamar en tests para garantizar la regla critica.

    Raises:
        ValueError: si encuentra una capa prohibida.
    """
    for layer in augmenter.layers:
        layer_name = type(layer).__name__
        if layer_name in FORBIDDEN_AUGMENTATIONS:
            raise ValueError(
                f"Augmentacion prohibida detectada: {layer_name}. "
                "Las augmentaciones que alteran color filtran la señal principal "
                "(palidez conjuntival). Ver src/preprocessing/augmentation.py."
            )
