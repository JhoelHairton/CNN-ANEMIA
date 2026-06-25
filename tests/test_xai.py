"""Tests unitarios de OE4 — XAI (HiResCAM/Grad-CAM, Integrated Gradients, metricas).

Usa modelos sinteticos diminutos (sin descargar ImageNet) para validar la mecanica:
    - CAM: shapes, rango [0,1], HiResCAM y Grad-CAM ambos validos.
    - IG: axioma de completeness (Sum IG ~= F(x)-F(baseline)), agregacion, concordancia.
    - metricas: predict_fn, curvas deletion/insertion, sparseness Gini, agregacion.
    - overlay: colorize / overlay / panel PNG.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import tensorflow as tf  # type: ignore

from src.xai.cam import build_grad_model, explain_cam, get_feature_layer_name
from src.xai.integrated_gradients import (
    aggregate_attributions,
    completeness_error,
    concordance_with_ablation,
    integrated_gradients,
)
from src.xai.metrics import (
    aggregate_faithfulness,
    deletion_curve,
    faithfulness,
    insertion_curve,
    make_predict_fn,
    sparseness_gini,
)
from src.xai.overlay import colorize, overlay_heatmap, save_panel


# =====================================================
# Fixtures: modelos sinteticos diminutos
# =====================================================


@pytest.fixture(scope="module")
def img_model() -> tf.keras.Model:
    """CNN minima solo-imagen: Input -> Conv2D -> GAP -> Dense(1, sigmoid)."""
    tf.random.set_seed(0)
    inp = tf.keras.Input(shape=(32, 32, 3), name="image")
    x = tf.keras.layers.Conv2D(8, 3, padding="same", activation="relu", name="conv_last")(inp)
    x = tf.keras.layers.GlobalAveragePooling2D(name="gap")(x)
    out = tf.keras.layers.Dense(1, activation="sigmoid", name="anemia_prob")(x)
    return tf.keras.Model(inp, out, name="tiny_img")


@pytest.fixture(scope="module")
def fusion_model() -> tf.keras.Model:
    """Fusion minima: [imagen, metadata(3)] -> sigmoid."""
    tf.random.set_seed(1)
    img = tf.keras.Input(shape=(16, 16, 3), name="image")
    x = tf.keras.layers.Conv2D(4, 3, padding="same", activation="relu", name="conv_last")(img)
    x = tf.keras.layers.GlobalAveragePooling2D(name="gap")(x)
    x = tf.keras.layers.Dense(4, activation="relu", name="latent")(x)
    meta = tf.keras.Input(shape=(3,), name="metadata")
    f = tf.keras.layers.Concatenate(name="fusion")([x, meta])
    f = tf.keras.layers.Dense(8, activation="relu", name="fc1")(f)
    out = tf.keras.layers.Dense(1, activation="sigmoid", name="anemia_prob")(f)
    return tf.keras.Model([img, meta], out, name="tiny_fusion")


@pytest.fixture
def imgs() -> np.ndarray:
    rng = np.random.default_rng(42)
    return rng.uniform(0, 255, size=(4, 32, 32, 3)).astype(np.float32)


# =====================================================
# Tests: CAM
# =====================================================


class TestCAM:
    def test_feature_layer_is_conv(self, img_model):
        assert get_feature_layer_name(img_model) == "conv_last"

    def test_hirescam_shape_and_range(self, img_model, imgs):
        hm = explain_cam(img_model, imgs, method="hirescam")
        assert hm.shape == (4, 32, 32)
        assert hm.min() >= 0.0 and hm.max() <= 1.0
        assert np.isfinite(hm).all()

    def test_gradcam_shape(self, img_model, imgs):
        hm = explain_cam(img_model, imgs, method="gradcam")
        assert hm.shape == (4, 32, 32)
        assert hm.min() >= 0.0 and hm.max() <= 1.0

    def test_single_image_adds_batch(self, img_model, imgs):
        hm = explain_cam(img_model, imgs[0], method="hirescam")
        assert hm.shape == (1, 32, 32)

    def test_custom_target_size(self, img_model, imgs):
        hm = explain_cam(img_model, imgs, method="hirescam", target_size=(64, 64))
        assert hm.shape == (4, 64, 64)

    def test_invalid_method_raises(self, img_model, imgs):
        with pytest.raises(ValueError):
            explain_cam(img_model, imgs, method="scorecam")

    def test_grad_model_reusable(self, img_model, imgs):
        gm, name = build_grad_model(img_model)
        assert name == "conv_last"
        hm = explain_cam(img_model, imgs, method="hirescam", grad_model=gm)
        assert hm.shape == (4, 32, 32)


# =====================================================
# Tests: Integrated Gradients
# =====================================================


class TestIntegratedGradients:
    def test_ig_shape(self, fusion_model):
        img = np.random.default_rng(0).uniform(0, 255, (16, 16, 3)).astype(np.float32)
        meta = np.array([1.2, 1.0, 0.0], dtype=np.float32)
        ig = integrated_gradients(fusion_model, img, meta, steps=32)
        assert ig.shape == (3,)
        assert np.isfinite(ig).all()

    def test_completeness_axiom(self, fusion_model):
        # Sum IG ~= F(x) - F(baseline). Con 256 pasos el error debe ser pequeno.
        img = np.random.default_rng(3).uniform(0, 255, (16, 16, 3)).astype(np.float32)
        meta = np.array([0.8, 1.0, 0.0], dtype=np.float32)
        ig = integrated_gradients(fusion_model, img, meta, steps=256)
        err = completeness_error(fusion_model, img, meta, ig)
        assert err < 0.02, f"completeness error demasiado alto: {err}"

    def test_aggregate_attributions_groups(self):
        ig = np.array([[2.0, 0.1, -0.1], [-2.0, 0.2, 0.0]], dtype=np.float32)
        agg = aggregate_attributions(ig, {"edad": [0], "genero": [1, 2]})
        assert agg["edad"] == pytest.approx(2.0)  # mean(|2|,|-2|)
        assert agg["genero"] == pytest.approx(0.15 + 0.05)  # mean|.1,.2| + mean|.1,0|

    def test_concordance_age_over_gender(self):
        imp = {"edad": 0.5, "genero": 0.1}
        delta = {"edad": 0.026, "genero": 0.007}
        c = concordance_with_ablation(imp, delta)
        assert c["ig_ranking"] == ["edad", "genero"]
        assert c["concordant"] is True

    def test_concordance_discordant(self):
        imp = {"edad": 0.1, "genero": 0.5}  # IG dice genero > edad
        delta = {"edad": 0.026, "genero": 0.007}  # ablacion dice edad > genero
        c = concordance_with_ablation(imp, delta)
        assert c["concordant"] is False


# =====================================================
# Tests: metricas de fidelidad
# =====================================================


class TestMetrics:
    def test_make_predict_fn_single(self, img_model, imgs):
        pf = make_predict_fn(img_model)
        probs = pf(imgs)
        assert probs.shape == (4,)
        assert (probs >= 0).all() and (probs <= 1).all()

    def test_make_predict_fn_fusion_requires_meta(self, fusion_model):
        pf = make_predict_fn(fusion_model)  # sin metadata_row
        batch = np.zeros((2, 16, 16, 3), dtype=np.float32)
        with pytest.raises(ValueError):
            pf(batch)

    def test_deletion_insertion_length(self, img_model, imgs):
        pf = make_predict_fn(img_model)
        hm = explain_cam(img_model, imgs[0], method="hirescam")[0]
        d = deletion_curve(pf, imgs[0], hm, steps=20)
        ins = insertion_curve(pf, imgs[0], hm, steps=20)
        assert len(d) == 21 and len(ins) == 21

    def test_faithfulness_keys(self, img_model, imgs):
        pf = make_predict_fn(img_model)
        hm = explain_cam(img_model, imgs[0], method="hirescam")[0]
        f = faithfulness(pf, imgs[0], hm, steps=15)
        assert set(f) == {"deletion_auc", "insertion_auc", "sparseness_gini"}

    def test_sparseness_uniform_vs_peak(self):
        uniform = np.ones((20, 20), dtype=np.float32)
        peak = np.zeros((20, 20), dtype=np.float32)
        peak[10, 10] = 1.0
        assert sparseness_gini(uniform) == pytest.approx(0.0, abs=1e-6)
        assert sparseness_gini(peak) > 0.9

    def test_aggregate_faithfulness(self):
        per = [
            {"deletion_auc": 0.2, "insertion_auc": 0.8, "sparseness_gini": 0.5},
            {"deletion_auc": 0.4, "insertion_auc": 0.6, "sparseness_gini": 0.3},
        ]
        agg = aggregate_faithfulness(per)
        assert agg["deletion_auc_mean"] == pytest.approx(0.3)
        assert agg["insertion_auc_mean"] == pytest.approx(0.7)


# =====================================================
# Tests: overlay
# =====================================================


class TestOverlay:
    def test_colorize_shape(self):
        hm = np.linspace(0, 1, 32 * 32).reshape(32, 32).astype(np.float32)
        c = colorize(hm)
        assert c.shape == (32, 32, 3)
        assert c.dtype == np.uint8

    def test_overlay_same_shape(self):
        img = np.random.default_rng(0).integers(0, 256, (32, 32, 3), dtype=np.uint8)
        hm = np.random.default_rng(1).random((32, 32)).astype(np.float32)
        out = overlay_heatmap(img, hm, alpha=0.4)
        assert out.shape == (32, 32, 3)
        assert out.dtype == np.uint8

    def test_save_panel_writes_png(self, tmp_path: Path):
        img = np.random.default_rng(0).integers(0, 256, (32, 32, 3), dtype=np.uint8)
        hm = np.random.default_rng(1).random((32, 32)).astype(np.float32)
        out = save_panel(
            tmp_path / "panel.png", img, {"HiResCAM": hm}, prob=0.73, label=1, sample_id="t001"
        )
        assert out.exists()
        assert out.stat().st_size > 0
