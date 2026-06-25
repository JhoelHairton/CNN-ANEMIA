"""HiResCAM y Grad-CAM nativos en TensorFlow (OE4, ADR 0005 + ADR 0014).

HiResCAM (Draelos & Carin 2020) es matematicamente mas fiel que Grad-CAM:
    Grad-CAM : cam = ReLU( Sum_k  mean_ij(dY/dA_k) * A_k )   (pesos = grad promediado)
    HiResCAM : cam = ReLU( Sum_k  (dY/dA_k) (.) A_k )        (producto elemento a elemento)
donde A_k son los mapas de la ultima capa convolucional (aqui: la salida 7x7x576 del
backbone MobileNetV3-small, la que alimenta el GAP) e Y es el score de la clase.

Se implementa en TF (no pytorch-grad-cam) porque el modelo de produccion es Keras/TFLite:
explicar una copia PyTorch invalidaria la XAI (ADR 0014).

CAM aplica a modelos solo-imagen (1 entrada) con cabeza secuencial tras el backbone.
El backbone MobileNetV3 es un submodelo Functional anidado: su `.output` pertenece al
grafo INTERNO del submodelo (desconectado de la entrada del padre). Por eso el grad-model
se reconstruye llamando las capas en secuencia sobre la entrada real (pesos compartidos),
capturando el mapa de caracteristicas conectado al input.
"""
from __future__ import annotations

from typing import Optional, Tuple

import cv2  # type: ignore
import numpy as np
import tensorflow as tf  # type: ignore

_EPS = 1e-8


def get_feature_layer_name(model: tf.keras.Model) -> str:
    """Nombre de la capa cuyo mapa se usa como objetivo de CAM.

    Preferencia: el ultimo submodelo Functional (backbone, p.ej. 'MobilenetV3small');
    su salida es el mapa final que alimenta el GAP. Si no hay submodelo, la ultima Conv2D.
    """
    for layer in reversed(model.layers):
        if isinstance(layer, tf.keras.Model):
            return layer.name
    for layer in reversed(model.layers):
        if isinstance(layer, tf.keras.layers.Conv2D):
            return layer.name
    raise ValueError("No se encontro backbone ni Conv2D para CAM en el modelo.")


def build_grad_model(
    model: tf.keras.Model, feature_layer_name: Optional[str] = None
) -> Tuple[tf.keras.Model, str]:
    """Modelo que devuelve (mapa_caracteristicas, prediccion), conectado al input real.

    Reconstruye el forward de forma secuencial sobre la entrada del modelo (reusando los
    objetos-capa, asi que comparte pesos y reproduce exactamente la prediccion original).
    Captura como `feat` la salida de la capa objetivo. Funciona tanto si el objetivo es un
    backbone anidado como una Conv2D plana.

    Requiere modelo de UNA entrada (clasificador de imagen) con cabeza secuencial.
    """
    if len(model.inputs) != 1:
        raise ValueError("CAM requiere un modelo de una sola entrada (solo imagen).")

    name = feature_layer_name or get_feature_layer_name(model)
    inp = model.input
    x = inp
    feat = None
    for layer in model.layers:
        if isinstance(layer, tf.keras.layers.InputLayer):
            continue
        x = layer(x)
        if layer.name == name:
            feat = x
    if feat is None:
        raise ValueError(f"No se encontro la capa objetivo '{name}' en el modelo.")

    grad_model = tf.keras.Model(inp, [feat, x])
    return grad_model, name


def compute_cam_batch(
    grad_model: tf.keras.Model,
    images: tf.Tensor,
    method: str = "hirescam",
    class_index: int = 0,
) -> np.ndarray:
    """CAM crudo (N, h, w) para un batch de imagenes (sin redimensionar).

    Args:
        grad_model: modelo de build_grad_model -> [feat, pred].
        images: tensor (N, H, W, 3) float32 [0,255].
        method: 'hirescam' o 'gradcam'.
        class_index: para salida multiclase; con sigmoid (1 dim) se ignora.

    Returns:
        np.ndarray (N, h, w) con ReLU aplicada (valores >= 0).
    """
    if method not in {"hirescam", "gradcam"}:
        raise ValueError(f"method debe ser 'hirescam' o 'gradcam'; recibido {method}")

    x = tf.convert_to_tensor(images, dtype=tf.float32)
    with tf.GradientTape() as tape:
        feat, preds = grad_model(x, training=False)
        tape.watch(feat)
        score = preds[:, 0] if preds.shape[-1] == 1 else preds[:, class_index]

    grads = tape.gradient(score, feat)  # (N, h, w, C)
    if grads is None:
        raise RuntimeError("Gradiente nulo: revisar conectividad del feature layer.")

    if method == "gradcam":
        weights = tf.reduce_mean(grads, axis=(1, 2), keepdims=True)  # (N,1,1,C)
        cam = tf.reduce_sum(weights * feat, axis=-1)  # (N,h,w)
    else:  # hirescam: producto elemento a elemento, sin promediar el gradiente
        cam = tf.reduce_sum(grads * feat, axis=-1)  # (N,h,w)

    return tf.nn.relu(cam).numpy()


def _resize_normalize(cam: np.ndarray, target_hw: Tuple[int, int]) -> np.ndarray:
    """Redimensiona cada mapa (h,w) a (H,W) y normaliza a [0,1] por imagen."""
    h, w = target_hw
    out = []
    for c in cam:
        r = cv2.resize(c.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        r = (r - r.min()) / (r.max() - r.min() + _EPS)
        out.append(r)
    return np.stack(out, axis=0)


def explain_cam(
    model: tf.keras.Model,
    images,
    method: str = "hirescam",
    feature_layer_name: Optional[str] = None,
    target_size: Optional[Tuple[int, int]] = None,
    grad_model: Optional[tf.keras.Model] = None,
) -> np.ndarray:
    """Mapas de saliencia CAM redimensionados a la imagen, en [0,1].

    Args:
        model: clasificador de imagen Keras (1 entrada).
        images: (N, H, W, 3) o (H, W, 3) float32 [0,255] (ADR 0012).
        method: 'hirescam' (default) o 'gradcam'.
        feature_layer_name: capa objetivo; None = backbone automatico.
        target_size: (H, W) de salida; None = tamano de entrada.
        grad_model: reutilizable (evita reconstruirlo por muestra).

    Returns:
        np.ndarray (N, H, W) con heatmaps normalizados [0,1].
    """
    imgs = np.asarray(images, dtype=np.float32)
    if imgs.ndim == 3:
        imgs = imgs[None, ...]

    if grad_model is None:
        grad_model, _ = build_grad_model(model, feature_layer_name)

    cam = compute_cam_batch(grad_model, imgs, method=method)
    hw = target_size or (imgs.shape[1], imgs.shape[2])
    return _resize_normalize(cam, hw)
