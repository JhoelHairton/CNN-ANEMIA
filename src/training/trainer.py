"""Loop de entrenamiento para OE2.

Configuracion (de config.yaml -> training):
    - Optimizer: Adam, lr=1e-4
    - Loss: binary_crossentropy
    - Metricas: accuracy, AUC
    - EarlyStopping: val_auc, patience=10, mode='max'
    - ModelCheckpoint: guarda el mejor por val_auc
    - TensorBoard: logs en results/logs/<run_name>/
    - class_weight 'balanced' (A12): compensa el desbalance ~60% anemia del
      CP-AnemiC. Ver compute_class_weights() y la nota sobre el colapso del
      baseline_cnn (F1=0) mas abajo.

Cada `train_model` devuelve TrainingResult con metricas finales + ruta al modelo.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np
import tensorflow as tf  # type: ignore

from src.utils import SEED, fix_seeds


@dataclass(frozen=True)
class TrainingConfig:
    """Hiperparametros de entrenamiento."""

    epochs_max: int = 50
    batch_size: int = 32
    learning_rate: float = 1e-4
    early_stopping_patience: int = 10
    early_stopping_monitor: str = "val_auc"
    early_stopping_mode: str = "max"
    seed: int = SEED


@dataclass(frozen=True)
class TrainingResult:
    """Resultado de una ejecucion de entrenamiento."""

    model_path: Path
    history: Dict[str, List[float]]
    best_val_metric: float
    best_epoch: int
    config: TrainingConfig
    run_name: str


def compute_class_weights(y_train: Sequence[int]) -> Dict[int, float]:
    """Calcula class_weight 'balanced' SOLO sobre y_train (A12).

    Usa sklearn.utils.class_weight.compute_class_weight con strategy 'balanced',
    que asigna a cada clase un peso inversamente proporcional a su frecuencia:
        w_c = n_total / (n_classes * n_c)

    Motivacion (A12 — manejo de desbalance):
        El CP-AnemiC esta desbalanceado (~60.5% anemia en train: {1:287, 0:187}).
        Sin reponderar, los modelos de baja capacidad colapsan a la clase
        mayoritaria. En particular el `baseline_cnn` (CNN desde cero, SIN transfer
        learning) entrenado sobre un n pequeno (474 imagenes de train) colapsa a
        predecir TODO no-anemia: confusion {tn:38, fp:0, fn:64, tp:0}, accuracy
        0.3725 y **F1=0.000** (ver results/reports/oe2_comparison.*). No es un error
        de medicion sino el comportamiento esperado de un modelo sin capacidad
        suficiente ante desbalance: sin priors de ImageNet no aprende la frontera
        minoritaria y minimiza la perdida prediciendo la clase frecuente.
        El balanceo de clases penaliza ese atajo (los falsos negativos de la clase
        minoritaria pesan mas) y da al baseline una oportunidad real de comparacion.
        Los modelos con transfer learning (MobileNetV3 / EfficientNetV2B0) ya
        discriminan bien; como el ranking usa AUC (insensible al umbral), el orden
        de los modelos buenos no cambia, pero el baseline deja de ser un 0.000 mudo.

    IMPORTANTE (no fuga): se calcula SOLO con las etiquetas de train; val y test
    nunca intervienen en el peso.

    Args:
        y_train: etiquetas 0/1 del split de entrenamiento.

    Returns:
        Dict {clase: peso} apto para model.fit(class_weight=...). Si y_train tiene
        una sola clase (caso degenerado), devuelve pesos neutros {c: 1.0}.
    """
    from sklearn.utils.class_weight import compute_class_weight

    y = np.asarray(list(y_train), dtype=int)
    classes = np.unique(y)
    if classes.size < 2:
        # Una sola clase: 'balanced' no esta definido; peso neutro.
        return {int(c): 1.0 for c in classes}
    weights = compute_class_weight(class_weight="balanced", classes=classes, y=y)
    return {int(c): float(w) for c, w in zip(classes, weights)}


def compile_model(
    model: tf.keras.Model,
    learning_rate: float = 1e-4,
) -> tf.keras.Model:
    """Compila el modelo con Adam + binary_crossentropy + accuracy + AUC."""
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="binary_crossentropy",
        metrics=[
            tf.keras.metrics.BinaryAccuracy(name="accuracy"),
            tf.keras.metrics.AUC(name="auc"),
            tf.keras.metrics.Precision(name="precision"),
            tf.keras.metrics.Recall(name="recall"),
        ],
    )
    return model


def build_callbacks(
    checkpoint_path: Path,
    log_dir: Optional[Path] = None,
    early_stopping_patience: int = 10,
    monitor: str = "val_auc",
    mode: str = "max",
) -> List[tf.keras.callbacks.Callback]:
    """Construye lista estandar de callbacks."""
    callbacks: List[tf.keras.callbacks.Callback] = [
        tf.keras.callbacks.EarlyStopping(
            monitor=monitor,
            patience=early_stopping_patience,
            mode=mode,
            restore_best_weights=True,
            verbose=1,
        ),
        tf.keras.callbacks.ModelCheckpoint(
            filepath=str(checkpoint_path),
            monitor=monitor,
            mode=mode,
            save_best_only=True,
            verbose=1,
        ),
        tf.keras.callbacks.TerminateOnNaN(),
    ]
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        callbacks.append(
            tf.keras.callbacks.TensorBoard(
                log_dir=str(log_dir),
                histogram_freq=1,
            )
        )
    return callbacks


def train_model(
    model: tf.keras.Model,
    train_ds: tf.data.Dataset,
    val_ds: tf.data.Dataset,
    run_name: str,
    output_dir: Path | str = "models",
    config: Optional[TrainingConfig] = None,
    enable_tensorboard: bool = True,
    class_weight: Optional[Dict[int, float]] = None,
) -> TrainingResult:
    """Entrena un modelo y devuelve TrainingResult.

    Args:
        model: modelo Keras ya compilado o no (se compila aqui si no esta).
        train_ds, val_ds: datasets tf.data.
        run_name: identificador del run (sirve para tag de checkpoint y TB).
        output_dir: carpeta para guardar el .h5.
        config: TrainingConfig. Si None usa defaults.
        enable_tensorboard: si True crea log_dir bajo results/logs/<run_name>.
        class_weight: dict {clase: peso} para reponderar el desbalance (A12).
            Tipicamente el resultado de compute_class_weights(y_train). Si None,
            model.fit no aplica reponderacion (comportamiento previo).

    Returns:
        TrainingResult con history, model_path, mejor metrica.
    """
    cfg = config or TrainingConfig()
    fix_seeds(cfg.seed)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    checkpoint_path = out / f"{run_name}_best.h5"

    log_dir: Optional[Path] = None
    if enable_tensorboard:
        log_dir = Path("results/logs") / run_name

    # Compilar solo si no esta compilado
    if not getattr(model, "_is_compiled", True):
        compile_model(model, learning_rate=cfg.learning_rate)

    callbacks = build_callbacks(
        checkpoint_path=checkpoint_path,
        log_dir=log_dir,
        early_stopping_patience=cfg.early_stopping_patience,
        monitor=cfg.early_stopping_monitor,
        mode=cfg.early_stopping_mode,
    )

    history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=cfg.epochs_max,
        callbacks=callbacks,
        class_weight=class_weight,  # A12: reponderacion 'balanced' (None = sin cambio)
        verbose=2,
    )

    hist: Dict[str, List[float]] = {k: list(map(float, v)) for k, v in history.history.items()}
    monitor_key = cfg.early_stopping_monitor
    monitor_history = hist.get(monitor_key, [])
    if monitor_history:
        best_idx = (
            int(max(range(len(monitor_history)), key=monitor_history.__getitem__))
            if cfg.early_stopping_mode == "max"
            else int(min(range(len(monitor_history)), key=monitor_history.__getitem__))
        )
        best_metric = float(monitor_history[best_idx])
        best_epoch = best_idx + 1
    else:
        best_metric = float("nan")
        best_epoch = -1

    return TrainingResult(
        model_path=checkpoint_path,
        history=hist,
        best_val_metric=best_metric,
        best_epoch=best_epoch,
        config=cfg,
        run_name=run_name,
    )
