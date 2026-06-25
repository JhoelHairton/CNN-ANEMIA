"""Construccion de tf.data.Dataset a partir del partition.json de OE1.

Modos de salida (segun el destino del entrenamiento o la cuantizacion):
    - float32 [0, 1]: training y FP32/FP16 inference.
    - uint8 [0, 255]: INT8 inference (inference_input_type=tf.uint8).

Pipeline para train:
    parse(path) -> load -> resize -> augmentation -> normalizacion -> (img, label)

Pipeline para val/test:
    parse(path) -> load -> resize -> normalizacion -> (img, label)

Importante:
    - El sharding queda implicito por el orden del partition.json.
    - El shuffle solo aplica al train set.
    - prefetch(AUTOTUNE) para overlap CPU<->GPU.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd
import tensorflow as tf  # type: ignore

import cv2  # type: ignore
import numpy as np

from src.utils import SEED

AUTOTUNE = tf.data.AUTOTUNE


def _cv2_convert_color(image_np: np.ndarray, color_space: bytes) -> np.ndarray:
    """Convierte una imagen RGB uint8 al espacio de color (ejecutado en tf.py_function).

    H1 (espacios de color): el modelo debe ENTRENARSE en el espacio elegido,
    no solo evaluarse. tf.image solo tiene rgb_to_hsv; LAB requiere OpenCV.
    Por eso usamos cv2 dentro de tf.py_function (es el unico camino para LAB en tf.data).
    """
    cs = color_space.decode() if isinstance(color_space, bytes) else str(color_space)
    img = image_np.astype(np.uint8)
    if cs == "rgb":
        return img
    if cs == "hsv":
        return cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    if cs == "lab":
        return cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    return img


def _decode_image(
    path: tf.Tensor, target_size: Tuple[int, int], color_space: str = "rgb"
) -> tf.Tensor:
    """Lee, decodifica, redimensiona y convierte al espacio de color (H1)."""
    raw = tf.io.read_file(path)
    img = tf.io.decode_image(raw, channels=3, expand_animations=False)
    img.set_shape([None, None, 3])
    img = tf.image.resize(img, target_size, method=tf.image.ResizeMethod.BILINEAR)
    img = tf.cast(img, tf.uint8)

    if color_space != "rgb":
        # Conversion de espacio de color via cv2 (tf.py_function).
        img = tf.py_function(
            func=lambda x: _cv2_convert_color(x.numpy(), color_space.encode()),
            inp=[img],
            Tout=tf.uint8,
        )
        img.set_shape([target_size[0], target_size[1], 3])
    return img


def _to_float_raw(image: tf.Tensor) -> tf.Tensor:
    """Convierte a float32 manteniendo el rango [0, 255].

    ADR 0012: cada modelo normaliza internamente (MobileNetV3 include_preprocessing,
    baseline con Rescaling). El pipeline entrega [0,255] crudo para evitar
    doble normalizacion y errores de rango.
    """
    return tf.cast(image, tf.float32)


def _normalize_uint8(image: tf.Tensor) -> tf.Tensor:
    """Mantiene la imagen en uint8 [0, 255] para INT8 inference."""
    return tf.cast(image, tf.uint8)


def load_partition_json(path: Path | str) -> Dict[str, List[str]]:
    """Carga partition.json generado por OE1."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"partition.json no encontrado: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    return {"train": data["train"], "val": data["val"], "test": data["test"]}


def labels_from_metadata(
    df: pd.DataFrame,
    paths: List[str],
    path_column: str = "image_path",
    label_column: str = "anemia",
) -> List[int]:
    """Mapea una lista de paths a la lista de labels segun el DataFrame.

    Args:
        df: metadata.csv cargado.
        paths: lista de paths (orden importa).
        path_column: nombre de la columna con el path en df.
        label_column: nombre de la columna con la label.

    Returns:
        Lista de labels en el mismo orden que paths.

    Raises:
        ValueError: si algun path no esta en df.
    """
    df_indexed = df.set_index(path_column)
    missing = [p for p in paths if p not in df_indexed.index]
    if missing:
        raise ValueError(
            f"{len(missing)} paths del partition no estan en metadata. "
            f"Primeros: {missing[:3]}"
        )
    return df_indexed.loc[paths, label_column].astype(int).tolist()


def build_dataset(
    paths: List[str],
    labels: List[int],
    target_size: Tuple[int, int] = (224, 224),
    batch_size: int = 32,
    shuffle: bool = False,
    augment_fn: Optional[Callable[[tf.Tensor], tf.Tensor]] = None,
    dtype: str = "float32",
    color_space: str = "rgb",
    seed: int = SEED,
    drop_remainder: bool = False,
) -> tf.data.Dataset:
    """Construye un tf.data.Dataset desde paths + labels.

    Args:
        paths: lista de paths absolutos a imagenes.
        labels: lista de labels (0/1) alineadas con paths.
        target_size: (H, W) para redimensionar.
        batch_size: tamano de batch.
        shuffle: True solo para train set.
        augment_fn: funcion que recibe tensor (H, W, 3) y devuelve aumentado.
            Aplicada antes de la normalizacion. Solo para train.
        dtype: 'float32' (train/FP32/FP16) o 'uint8' (INT8 inference).
        seed: semilla del shuffle.
        drop_remainder: drop ultimo batch incompleto.

    Returns:
        tf.data.Dataset que produce (image_batch, label_batch).

    Raises:
        ValueError: si dtype invalido o paths/labels desalineados.
    """
    if dtype not in {"float32", "uint8"}:
        raise ValueError(f"dtype debe ser 'float32' o 'uint8'; recibido {dtype}")
    if len(paths) != len(labels):
        raise ValueError(
            f"Desalineacion paths ({len(paths)}) vs labels ({len(labels)})"
        )

    normalize = _to_float_raw if dtype == "float32" else _normalize_uint8

    ds = tf.data.Dataset.from_tensor_slices((list(paths), list(labels)))

    if shuffle:
        ds = ds.shuffle(buffer_size=min(len(paths), 4096), seed=seed, reshuffle_each_iteration=True)

    def _load_and_label(path: tf.Tensor, label: tf.Tensor) -> Tuple[tf.Tensor, tf.Tensor]:
        img = _decode_image(path, target_size, color_space=color_space)
        return img, label

    ds = ds.map(_load_and_label, num_parallel_calls=AUTOTUNE)

    if augment_fn is not None:
        def _augment(img: tf.Tensor, label: tf.Tensor) -> Tuple[tf.Tensor, tf.Tensor]:
            return augment_fn(img), label
        ds = ds.map(_augment, num_parallel_calls=AUTOTUNE)

    def _normalize(img: tf.Tensor, label: tf.Tensor) -> Tuple[tf.Tensor, tf.Tensor]:
        return normalize(img), tf.cast(label, tf.float32)

    ds = ds.map(_normalize, num_parallel_calls=AUTOTUNE)
    ds = ds.batch(batch_size, drop_remainder=drop_remainder)
    ds = ds.prefetch(AUTOTUNE)
    return ds


def representative_dataset(
    paths: List[str],
    target_size: Tuple[int, int] = (224, 224),
    n_samples: int = 150,
    color_space: str = "rgb",
    seed: int = SEED,
):
    """Generador para cuantizacion INT8 (representative_dataset).

    Itera sobre n_samples imagenes en float32 [0,255] (ADR 0012), en el mismo
    espacio de color que el entrenamiento (H1).

    Args:
        paths: lista de paths (puede ser el train set completo).
        target_size: (H, W).
        n_samples: cuantas muestras (default 150 segun config.yaml).
        color_space: 'rgb' / 'hsv' / 'lab' (debe coincidir con el entrenamiento).
        seed: semilla del subsampleo.

    Yields:
        Lista con un tensor float32 (1, H, W, 3) por iteracion.
    """
    rng = np.random.default_rng(seed)
    if n_samples > len(paths):
        n_samples = len(paths)
    sample = rng.choice(paths, size=n_samples, replace=False).tolist()

    for p in sample:
        img = _decode_image(tf.constant(p), target_size, color_space=color_space)
        img = _to_float_raw(img)  # ADR 0012: [0,255], el modelo normaliza interno
        img = tf.expand_dims(img, axis=0)  # (1, H, W, 3)
        yield [img]
