"""Pipeline tf.data multi-input para la fusion tardia (OE3).

Para A1/A2/A3 el dataset entrega ((imagen, metadata), label).
Para A0 reusa el pipeline solo-imagen de OE2 (build_dataset de src.training).

La imagen se carga en [0,255] (ADR 0012); el modelo normaliza internamente.
La metadata viene pre-calculada como matriz (N, dims) por src.fusion.metadata.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np
import tensorflow as tf  # type: ignore

from src.training.data_pipeline import _decode_image, _to_float_raw
from src.utils import SEED

AUTOTUNE = tf.data.AUTOTUNE


def build_fusion_dataset(
    paths: List[str],
    metadata: np.ndarray,
    labels: List[int],
    target_size: Tuple[int, int] = (224, 224),
    batch_size: int = 32,
    shuffle: bool = False,
    color_space: str = "rgb",
    seed: int = SEED,
) -> tf.data.Dataset:
    """Construye un tf.data.Dataset multi-input para fusion.

    Args:
        paths: rutas absolutas a imagenes.
        metadata: matriz (N, dims) alineada con paths (dims > 0).
        labels: labels 0/1 alineadas.
        target_size: (H, W).
        batch_size: tamano de batch.
        shuffle: True para train.
        color_space: espacio de color (consistente con OE2).
        seed: semilla del shuffle.

    Returns:
        tf.data.Dataset que produce ((image, metadata), label).

    Raises:
        ValueError: si dims de metadata == 0 (usar pipeline solo-imagen para A0)
            o si hay desalineacion N.
    """
    n = len(paths)
    if metadata.shape[0] != n or len(labels) != n:
        raise ValueError(
            f"Desalineacion: paths={n}, metadata={metadata.shape[0]}, labels={len(labels)}"
        )
    if metadata.shape[1] == 0:
        raise ValueError(
            "metadata sin dimensiones (A0). Usar src.training.data_pipeline.build_dataset."
        )

    metadata = metadata.astype(np.float32)

    ds = tf.data.Dataset.from_tensor_slices(
        (list(paths), metadata, list(labels))
    )

    if shuffle:
        ds = ds.shuffle(buffer_size=min(n, 4096), seed=seed, reshuffle_each_iteration=True)

    def _load(path, meta, label):
        img = _decode_image(path, target_size, color_space=color_space)
        img = _to_float_raw(img)  # [0,255]
        return (img, meta), tf.cast(label, tf.float32)

    ds = ds.map(_load, num_parallel_calls=AUTOTUNE)
    ds = ds.batch(batch_size)
    ds = ds.prefetch(AUTOTUNE)
    return ds


def load_split_images_and_meta(
    paths: List[str],
    metadata: np.ndarray,
    target_size: Tuple[int, int],
    color_space: str,
    dataset_root,
) -> Tuple[List[np.ndarray], np.ndarray]:
    """Carga imagenes (uint8) + metadata para inferencia/evaluacion en memoria.

    Devuelve (lista de imagenes uint8 [0,255], matriz metadata).
    Usado por la evaluacion de ablacion sobre el modelo Keras (no TFLite).
    """
    import cv2  # type: ignore
    from pathlib import Path

    from src.preprocessing.color_spaces import ColorSpace, to_color_space

    cs = ColorSpace(color_space)
    images: List[np.ndarray] = []
    for rel in paths:
        abs_path = Path(dataset_root) / rel
        img_bgr = cv2.imread(str(abs_path), cv2.IMREAD_COLOR)
        if img_bgr is None:
            raise FileNotFoundError(f"No se pudo leer {abs_path}")
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        img_rgb = cv2.resize(img_rgb, target_size, interpolation=cv2.INTER_LINEAR)
        images.append(to_color_space(img_rgb, cs).astype(np.uint8))
    return images, metadata.astype(np.float32)
