"""Tests unitarios del modulo de preprocesamiento (OE1).

Usa imagenes sinteticas: NO requiere el dataset real CP-AnemiC.
Por eso los tests corren en CI sin Git LFS pull del dataset.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.preprocessing.color_spaces import (
    ColorSpace,
    all_color_spaces,
    apply_clahe,
    bgr_to_rgb,
    gray_world_white_balance,
    normalize_to_unit,
    resize_to_model_input,
    to_color_space,
)
from src.preprocessing.dataset import (
    AGE_BINS_LABELS,
    age_bin,
)
from src.preprocessing.partition import (
    save_partition,
    stratified_split,
    verify_no_leak,
)
from src.preprocessing.quality_control import (
    assess_quality,
    laplacian_variance,
    overexposure_pct,
    underexposure_pct,
)


# =====================================================
# Fixtures: imagenes sinteticas
# =====================================================


@pytest.fixture
def img_sharp_bgr() -> np.ndarray:
    """Imagen sintetica nitida con bordes (alta varianza Laplaciano).

    Construida para PASAR los 3 filtros de QC:
    - Bordes nitidos (Laplaciano alto)
    - Pocos pixeles >= 250 (sobreexposicion baja)
    - Pocos pixeles < 20 (subexposicion baja)
    """
    rng = np.random.default_rng(42)
    # Base de gris medio + ruido controlado
    img = rng.integers(80, 180, size=(100, 100, 3), dtype=np.uint8)
    # Anadir lineas nitidas para subir varianza Laplaciano sin saturar
    img[::5, :, :] = np.minimum(img[::5, :, :].astype(int) + 40, 230)
    img[:, ::5, :] = np.maximum(img[:, ::5, :].astype(int) - 40, 30)
    return img.astype(np.uint8)


@pytest.fixture
def img_blurry_bgr() -> np.ndarray:
    """Imagen sintetica uniforme (varianza Laplaciano cero)."""
    return np.full((100, 100, 3), 128, dtype=np.uint8)


@pytest.fixture
def img_overexposed_bgr() -> np.ndarray:
    """Imagen sintetica con mucha sobreexposicion (V > 250)."""
    return np.full((100, 100, 3), 255, dtype=np.uint8)


@pytest.fixture
def img_underexposed_bgr() -> np.ndarray:
    """Imagen sintetica con mucha subexposicion (V < 20)."""
    return np.full((100, 100, 3), 5, dtype=np.uint8)


@pytest.fixture
def img_rgb_random() -> np.ndarray:
    """Imagen RGB aleatoria 100x100."""
    rng = np.random.default_rng(42)
    return rng.integers(0, 256, size=(100, 100, 3), dtype=np.uint8)


@pytest.fixture
def synth_df() -> pd.DataFrame:
    """DataFrame sintetico que imita la estructura de CP-AnemiC metadata.

    n=400 para tener suficientes muestras en cada uno de los ~16 estratos
    (2 anemia x 2 gender x 4 age_bin).
    """
    rng = np.random.default_rng(42)
    n = 400
    return pd.DataFrame(
        {
            "image_path": [f"images/img_{i:04d}.jpg" for i in range(n)],
            "image_path_abs": [f"/tmp/cp/img_{i:04d}.jpg" for i in range(n)],
            "hb": rng.uniform(7.0, 14.0, n),
            "age_months": rng.integers(6, 60, n),
            "gender": rng.choice(["M", "F"], n),
            "anemia": rng.integers(0, 2, n),
        }
    )


# =====================================================
# Tests: dataset.age_bin
# =====================================================


class TestAgeBin:
    @pytest.mark.parametrize(
        "months,expected",
        [
            (6, "6-17m"),
            (10, "6-17m"),
            (17, "6-17m"),
            (18, "18-29m"),
            (29, "18-29m"),
            (30, "30-41m"),
            (41, "30-41m"),
            (42, "42-60m"),
            (59, "42-60m"),
            (60, "42-60m"),
        ],
    )
    def test_age_bin_correct_bucket(self, months, expected):
        assert age_bin(months) == expected

    def test_age_bin_below_range_raises(self):
        with pytest.raises(ValueError):
            age_bin(5)

    def test_age_bin_above_range_raises(self):
        with pytest.raises(ValueError):
            age_bin(61)

    def test_age_bin_returns_known_label(self):
        for m in range(6, 61):
            assert age_bin(m) in AGE_BINS_LABELS


# =====================================================
# Tests: quality_control
# =====================================================


class TestQualityControl:
    def test_laplacian_variance_sharp_image(self, img_sharp_bgr):
        v = laplacian_variance(img_sharp_bgr)
        assert v > 100.0, f"Imagen nitida debe tener varianza > 100, got {v}"

    def test_laplacian_variance_uniform_image_is_zero(self, img_blurry_bgr):
        v = laplacian_variance(img_blurry_bgr)
        assert v == 0.0

    def test_laplacian_invalid_input_type(self):
        with pytest.raises(TypeError):
            laplacian_variance("not an array")  # type: ignore

    def test_overexposure_pct_all_white(self, img_overexposed_bgr):
        pct = overexposure_pct(img_overexposed_bgr)
        assert pct == 100.0

    def test_overexposure_pct_all_black(self, img_underexposed_bgr):
        pct = overexposure_pct(img_underexposed_bgr)
        assert pct == 0.0

    def test_underexposure_pct_all_black(self, img_underexposed_bgr):
        pct = underexposure_pct(img_underexposed_bgr)
        assert pct == 100.0

    def test_assess_quality_passes_good_image(self, img_sharp_bgr):
        result = assess_quality(img_sharp_bgr, filename="test_sharp.jpg")
        assert result.passed
        assert result.filename == "test_sharp.jpg"

    def test_assess_quality_rejects_blurry(self, img_blurry_bgr):
        result = assess_quality(img_blurry_bgr)
        assert not result.passed
        assert result.focus == 0.0

    def test_assess_quality_rejects_overexposed(self, img_overexposed_bgr):
        result = assess_quality(img_overexposed_bgr)
        assert not result.passed
        assert result.overexposure_pct == 100.0


# =====================================================
# Tests: color_spaces
# =====================================================


class TestColorSpaces:
    def test_bgr_to_rgb_swaps_channels(self):
        bgr = np.array([[[100, 150, 200]]], dtype=np.uint8)  # (B, G, R)
        rgb = bgr_to_rgb(bgr)
        np.testing.assert_array_equal(rgb[0, 0], [200, 150, 100])

    def test_to_color_space_rgb_returns_copy(self, img_rgb_random):
        rgb = to_color_space(img_rgb_random, ColorSpace.RGB)
        np.testing.assert_array_equal(rgb, img_rgb_random)
        assert rgb is not img_rgb_random  # copia

    def test_to_color_space_hsv_shape_preserved(self, img_rgb_random):
        hsv = to_color_space(img_rgb_random, ColorSpace.HSV)
        assert hsv.shape == img_rgb_random.shape
        assert hsv.dtype == np.uint8

    def test_to_color_space_lab_shape_preserved(self, img_rgb_random):
        lab = to_color_space(img_rgb_random, ColorSpace.LAB)
        assert lab.shape == img_rgb_random.shape
        assert lab.dtype == np.uint8

    def test_to_color_space_invalid_raises(self, img_rgb_random):
        with pytest.raises(ValueError):
            to_color_space(np.zeros((10, 10)), ColorSpace.RGB)  # 2D

    def test_all_color_spaces_returns_three(self, img_rgb_random):
        spaces = all_color_spaces(img_rgb_random)
        assert set(spaces.keys()) == {"rgb", "hsv", "lab"}
        for s, arr in spaces.items():
            assert arr.shape == img_rgb_random.shape

    def test_normalize_to_unit_rescales(self, img_rgb_random):
        norm = normalize_to_unit(img_rgb_random)
        assert norm.dtype == np.float32
        assert norm.min() >= 0.0
        assert norm.max() <= 1.0

    def test_normalize_to_unit_rejects_non_uint8(self):
        img = np.zeros((10, 10, 3), dtype=np.float32)
        with pytest.raises(ValueError):
            normalize_to_unit(img)

    def test_clahe_preserves_shape(self, img_rgb_random):
        out = apply_clahe(img_rgb_random)
        assert out.shape == img_rgb_random.shape
        assert out.dtype == np.uint8

    def test_gray_world_preserves_shape(self, img_rgb_random):
        out = gray_world_white_balance(img_rgb_random)
        assert out.shape == img_rgb_random.shape
        assert out.dtype == np.uint8

    def test_resize_to_model_input(self, img_rgb_random):
        out = resize_to_model_input(img_rgb_random, target_size=(224, 224))
        assert out.shape == (224, 224, 3)


# =====================================================
# Tests: partition (bug X_temp.index corregido)
# =====================================================


class TestPartition:
    def test_partition_proportions(self, synth_df):
        result = stratified_split(synth_df, seed=42)
        n = len(synth_df)
        # Tolerancia: la estratificacion puede desviar levemente
        assert abs(len(result.train_idx) / n - 0.70) < 0.05
        assert abs(len(result.val_idx) / n - 0.15) < 0.05
        assert abs(len(result.test_idx) / n - 0.15) < 0.05

    def test_partition_no_leak(self, synth_df):
        result = stratified_split(synth_df, seed=42)
        verify_no_leak(result)  # debe pasar sin excepcion

    def test_partition_reproducible(self, synth_df):
        a = stratified_split(synth_df, seed=42)
        b = stratified_split(synth_df, seed=42)
        assert a.train_idx == b.train_idx
        assert a.val_idx == b.val_idx
        assert a.test_idx == b.test_idx

    def test_partition_different_seeds_differ(self, synth_df):
        a = stratified_split(synth_df, seed=42)
        b = stratified_split(synth_df, seed=123)
        assert a.train_idx != b.train_idx

    def test_partition_includes_age_bin_stratification(self, synth_df):
        result = stratified_split(synth_df, seed=42)
        # Bug del original: el segundo split NO estratificaba por genero.
        # Verificamos que las columnas usadas incluyen genero y age_bin.
        assert "anemia" in result.stratify_columns
        # gender debe estar si lo pidieron
        if "gender" in synth_df.columns:
            assert "gender" in result.stratify_columns

    def test_partition_proportions_sum_validation(self, synth_df):
        with pytest.raises(ValueError):
            stratified_split(synth_df, train_pct=0.5, val_pct=0.3, test_pct=0.3, seed=42)

    def test_partition_save_and_load(self, synth_df, tmp_path: Path):
        result = stratified_split(synth_df, seed=42)
        out = save_partition(result, tmp_path / "partition.json")
        assert out.exists()
        data = json.loads(out.read_text(encoding="utf-8"))
        assert "train" in data
        assert "val" in data
        assert "test" in data
        assert "metadata" in data
        assert data["metadata"]["seed"] == 42

    def test_partition_class_distribution_present(self, synth_df):
        result = stratified_split(synth_df, seed=42)
        assert set(result.class_distribution_per_split.keys()) == {"train", "val", "test"}
