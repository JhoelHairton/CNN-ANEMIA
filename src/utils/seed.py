"""Semilla aleatoria global para reproducibilidad controlada por semilla.

ADR 0001 (Docker) + Protocolo de Reproducibilidad del PPI sec 11.

Alcance de la reproducibilidad (A13 — claim honesto):
    - La PARTICION (data/processed/partition.json) y el PREPROCESAMIENTO se
      ejecutan en CPU con semilla fija => son DETERMINISTAS y reproducibles
      exactamente entre corridas.
    - El ENTRENAMIENTO en GPU NO es bit-exacto: el determinismo de ops de GPU
      (tf.config.experimental.enable_op_determinism) esta DESACTIVADO por defecto
      por su incompatibilidad con el backprop de fused batch-norm congelada
      (fine-tuning con BN frozen, ADR 0012). Por eso hablamos de "reproducibilidad
      controlada por semilla", no de "bit-exactitud" en GPU. Para reproducir
      metricas, reportarlas con tolerancia (p.ej. +/- en AUC) o promediar semillas;
      o usar deterministic_ops=True en evaluacion/inferencia sobre CPU.

Uso:
    from src.utils import fix_seeds
    fix_seeds()  # usa SEED=42 por defecto
"""
from __future__ import annotations

import os
import random
from typing import Optional

import numpy as np

SEED: int = 42


def fix_seeds(seed: Optional[int] = None, deterministic_ops: bool = False) -> int:
    """Fija la semilla global en numpy, random, tensorflow, torch y PYTHONHASHSEED.

    Args:
        seed: semilla. Si None, usa SEED (42).
        deterministic_ops: si True, activa tf.config.experimental.enable_op_determinism().
            Default False porque el determinismo de ops GPU es INCOMPATIBLE con el
            backprop de fused batch-norm cuando las BN estan congeladas (fine-tuning
            con BN frozen, ADR 0012). Con determinismo activo, TF lanza:
            "A deterministic GPU implementation of fused batch-norm backprop, when
            training is disabled, is not currently available."
            La reproducibilidad CONTROLADA POR SEMILLA (set_seed) se mantiene; lo que
            NO se garantiza con el default es la bit-exactitud de las ops de GPU.
            La particion y el preprocesamiento (CPU, semilla fija) SI son deterministas
            con independencia de este flag. Activar deterministic_ops=True solo para
            evaluacion/tests/inferencia en CPU, donde el determinismo total es viable.

    Returns:
        La semilla efectivamente aplicada.

    Notes:
        TensorFlow y PyTorch se importan lazy para evitar dependencias duras
        si el modulo se usa fuera del contenedor ml.
    """
    s = SEED if seed is None else int(seed)

    os.environ["PYTHONHASHSEED"] = str(s)
    random.seed(s)
    np.random.seed(s)

    # TensorFlow (lazy import)
    try:
        import tensorflow as tf  # type: ignore

        tf.random.set_seed(s)
        # API unificada Keras
        try:
            tf.keras.utils.set_random_seed(s)
        except AttributeError:
            pass
        # Determinismo a nivel de operaciones: OPCIONAL (ver docstring).
        if deterministic_ops:
            try:
                tf.config.experimental.enable_op_determinism()
            except AttributeError:
                pass
    except ImportError:
        pass

    # PyTorch (lazy import)
    try:
        import torch  # type: ignore

        torch.manual_seed(s)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(s)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    except ImportError:
        pass

    return s
