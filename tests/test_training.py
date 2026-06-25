"""Tests unitarios de OE2 — Training pipeline.

Smoke tests SIN entrenar de verdad:
    - Constructores devuelven Keras Model con shapes correctos.
    - count_parameters da numeros razonables.
    - data_pipeline produce batches con shape esperado.
    - quantization FP32 / FP16 generan archivos .tflite validos.
    - TFLiteRunner carga e infiere sobre imagen sintetica.

INT8 se testea con un mini-dataset sintetico (sin descargar CP-AnemiC).
EfficientNet-Lite0 se omite del CI porque requiere TF-Hub (descarga).
"""
from __future__ import annotations

from pathlib import Path
from typing import List

import numpy as np
import pytest
import tensorflow as tf  # type: ignore

from src.training import (
    Architecture,
    build_baseline_cnn,
    build_mobilenet_v3_small,
    build_model,
)
from src.training.benchmark import (
    TFLiteRunner,
    evaluate_tflite,
    summarize_benchmark,
)
from src.training.data_pipeline import build_dataset, labels_from_metadata, load_partition_json
from src.training.models import count_parameters
from src.training.quantization import QuantLevel, to_fp16, to_fp32, to_int8
from src.training.trainer import TrainingConfig, compile_model


# =====================================================
# Fixtures comunes
# =====================================================


@pytest.fixture(scope="module")
def baseline_model() -> tf.keras.Model:
    """Baseline CNN compartido (reusa para velocidad)."""
    return build_baseline_cnn(input_shape=(64, 64, 3))


@pytest.fixture
def synth_images(tmp_path: Path) -> List[Path]:
    """Crea 10 imagenes sinteticas JPG en disco."""
    rng = np.random.default_rng(42)
    paths: List[Path] = []
    for i in range(10):
        img = rng.integers(0, 256, (64, 64, 3), dtype=np.uint8)
        p = tmp_path / f"img_{i:03d}.jpg"
        tf.io.write_file(str(p), tf.io.encode_jpeg(img))
        paths.append(p)
    return paths


# =====================================================
# Tests: models factory
# =====================================================


class TestModels:
    def test_mobilenet_v3_small_output_shape(self):
        m = build_mobilenet_v3_small()
        assert m.input_shape == (None, 224, 224, 3)
        assert m.output_shape == (None, 1)

    def test_mobilenet_v3_small_batchnorm_frozen(self):
        # ADR 0012: fine-tuning con BatchNorm congeladas.
        # Las conv son entrenables; las BN NO (usan moving stats de ImageNet).
        import tensorflow as tf
        m = build_mobilenet_v3_small(trainable_backbone=True, freeze_batchnorm=True)
        # Buscar el submodelo backbone
        backbone = None
        for layer in m.layers:
            if isinstance(layer, tf.keras.Model):
                backbone = layer
                break
        assert backbone is not None, "No se encontro el backbone"
        bn_layers = [l for l in backbone.layers if isinstance(l, tf.keras.layers.BatchNormalization)]
        assert len(bn_layers) > 0, "MobileNetV3 debe tener capas BatchNorm"
        for bn in bn_layers:
            assert not bn.trainable, f"BatchNorm {bn.name} debe estar congelada (ADR 0012)"

    def test_baseline_cnn_output_shape(self):
        m = build_baseline_cnn()
        assert m.input_shape == (None, 224, 224, 3)
        assert m.output_shape == (None, 1)

    def test_baseline_cnn_custom_input(self):
        m = build_baseline_cnn(input_shape=(64, 64, 3))
        assert m.input_shape == (None, 64, 64, 3)

    def test_count_parameters_baseline(self):
        m = build_baseline_cnn(input_shape=(64, 64, 3))
        params = count_parameters(m)
        assert params["total"] > 0
        assert params["trainable"] > 0
        assert params["total"] == params["trainable"] + params["non_trainable"]

    def test_build_model_dispatcher(self):
        m = build_model(Architecture.BASELINE_CNN, input_shape=(64, 64, 3))
        assert m.name == "baseline_cnn"

    def test_build_model_unknown_arch_raises(self):
        with pytest.raises(ValueError):
            build_model("not_an_arch")


# =====================================================
# Tests: trainer (sin fit completo)
# =====================================================


class TestTrainer:
    def test_training_config_defaults(self):
        cfg = TrainingConfig()
        assert cfg.epochs_max == 50
        assert cfg.batch_size == 32
        assert cfg.learning_rate == 1e-4
        assert cfg.early_stopping_monitor == "val_auc"
        assert cfg.early_stopping_mode == "max"
        assert cfg.seed == 42

    def test_compile_model_has_metrics(self, baseline_model):
        compiled = compile_model(baseline_model)
        metric_names = [m.name for m in compiled.metrics]
        # tras compile las metricas existen como variables internas
        assert compiled.optimizer is not None
        assert compiled.loss == "binary_crossentropy"

    def test_compile_uses_adam(self, baseline_model):
        compiled = compile_model(baseline_model, learning_rate=2e-4)
        assert isinstance(compiled.optimizer, tf.keras.optimizers.Adam)


# =====================================================
# Tests: data_pipeline
# =====================================================


class TestDataPipeline:
    def test_build_dataset_float32_shape(self, synth_images):
        paths = [str(p) for p in synth_images]
        labels = [0, 1] * 5
        ds = build_dataset(paths, labels, target_size=(64, 64), batch_size=4, dtype="float32")
        batch = next(iter(ds))
        x, y = batch
        assert x.shape[1:] == (64, 64, 3)
        assert x.dtype == tf.float32
        # ADR 0012: el pipeline entrega [0,255] crudo (cada modelo normaliza interno)
        assert float(tf.reduce_max(x)) <= 255.0
        assert float(tf.reduce_min(x)) >= 0.0
        assert y.dtype == tf.float32

    def test_build_dataset_uint8(self, synth_images):
        paths = [str(p) for p in synth_images]
        labels = [0, 1] * 5
        ds = build_dataset(paths, labels, target_size=(64, 64), batch_size=4, dtype="uint8")
        x, _ = next(iter(ds))
        assert x.dtype == tf.uint8
        assert int(tf.reduce_max(x)) <= 255

    def test_build_dataset_invalid_dtype(self, synth_images):
        with pytest.raises(ValueError):
            build_dataset(
                [str(synth_images[0])], [0], target_size=(64, 64), batch_size=1, dtype="int16"
            )

    def test_build_dataset_misaligned_raises(self):
        with pytest.raises(ValueError):
            build_dataset(["a.jpg", "b.jpg"], [0], target_size=(64, 64))

    def test_load_partition_json(self, tmp_path: Path):
        import json
        p = tmp_path / "partition.json"
        p.write_text(json.dumps({
            "train": ["a.jpg"], "val": ["b.jpg"], "test": ["c.jpg"],
        }))
        data = load_partition_json(p)
        assert set(data.keys()) == {"train", "val", "test"}

    def test_labels_from_metadata(self):
        import pandas as pd
        df = pd.DataFrame({"image_path": ["a.jpg", "b.jpg", "c.jpg"], "anemia": [1, 0, 1]})
        labels = labels_from_metadata(df, ["a.jpg", "c.jpg"])
        assert labels == [1, 1]


# =====================================================
# Tests: quantization
# =====================================================


class TestQuantization:
    def test_to_fp32_creates_tflite(self, baseline_model, tmp_path: Path):
        out = tmp_path / "model_fp32.tflite"
        result = to_fp32(baseline_model, out)
        assert out.exists()
        assert result.level == QuantLevel.FP32
        assert result.size_bytes > 0
        assert result.inference_input_type == "float32"

    def test_to_fp16_creates_tflite_smaller(self, baseline_model, tmp_path: Path):
        out32 = tmp_path / "m_fp32.tflite"
        out16 = tmp_path / "m_fp16.tflite"
        r32 = to_fp32(baseline_model, out32)
        r16 = to_fp16(baseline_model, out16)
        assert r16.level == QuantLevel.FP16
        assert r16.size_bytes > 0
        # FP16 deberia ser <= FP32 (no estrictamente menor con modelos chicos)
        assert r16.size_bytes <= r32.size_bytes

    def test_to_int8_creates_tflite_with_uint8_io(self, baseline_model, tmp_path: Path, synth_images):
        out = tmp_path / "m_int8.tflite"

        def rep_dataset():
            for p in synth_images[:3]:
                raw = tf.io.read_file(str(p))
                img = tf.io.decode_image(raw, channels=3, expand_animations=False)
                img.set_shape([None, None, 3])
                img = tf.image.resize(img, (64, 64))
                img = tf.cast(img, tf.float32)  # ADR 0012: [0,255] crudo (el modelo normaliza interno)
                yield [tf.expand_dims(img, axis=0)]

        result = to_int8(baseline_model, out, rep_dataset)
        assert out.exists()
        assert result.level == QuantLevel.INT8
        assert result.inference_input_type == "uint8"
        assert result.inference_output_type == "uint8"


# =====================================================
# Tests: benchmark (TFLiteRunner)
# =====================================================


class TestBenchmark:
    def test_runner_loads_and_predicts(self, baseline_model, tmp_path: Path):
        out = tmp_path / "m.tflite"
        to_fp32(baseline_model, out)
        runner = TFLiteRunner(out)
        # baseline_model use input (64,64,3)
        dummy = np.zeros((64, 64, 3), dtype=np.uint8)
        prob = runner.predict_one(dummy)
        assert 0.0 <= prob <= 1.0

    def test_evaluate_tflite_small(self, baseline_model, tmp_path: Path):
        out = tmp_path / "m.tflite"
        to_fp32(baseline_model, out)
        rng = np.random.default_rng(42)
        images = [rng.integers(0, 256, (64, 64, 3), dtype=np.uint8) for _ in range(8)]
        labels = [0, 1, 0, 1, 0, 1, 0, 1]
        metrics = evaluate_tflite(
            out,
            images,
            labels,
            model_name="baseline",
            quant_level="fp32",
            warmup=1,
            iterations=3,
        )
        assert 0.0 <= metrics.accuracy <= 1.0
        assert metrics.latency_ms_mean > 0
        assert metrics.size_mb > 0
        assert set(metrics.confusion.keys()) == {"tn", "fp", "fn", "tp"}

    def test_summarize_benchmark_table(self, baseline_model, tmp_path: Path):
        out = tmp_path / "m.tflite"
        to_fp32(baseline_model, out)
        rng = np.random.default_rng(42)
        images = [rng.integers(0, 256, (64, 64, 3), dtype=np.uint8) for _ in range(4)]
        labels = [0, 1, 0, 1]
        m = evaluate_tflite(out, images, labels, "baseline", "fp32", warmup=1, iterations=2)
        table = summarize_benchmark([m])
        assert "Acc" in table
        assert "baseline" in table
        assert "FP32" in table
