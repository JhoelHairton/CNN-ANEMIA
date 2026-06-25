"""Tests unitarios de OE3 — Fusion tardia + ablacion (A0-A3) + estadistica.

Smoke tests SIN entrenar de verdad ni descargar pesos ImageNet (weights=None):
    - metadata: dims por config, Z-score de edad, one-hot de genero, contrato.
    - models: A0 = 1 input (solo imagen); A1/A2/A3 = 2 inputs [imagen, metadata].
    - data_pipeline: dataset multi-input produce ((img, meta), label).
    - stats: McNemar pareado, Holm, Cochran Q, power analysis (MDE).

Coherente con ADR 0004 (contrato edad mean/std del train para Kotlin) y la
arquitectura de fusion del PPI sec 8.3.1.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
import pytest
import tensorflow as tf  # type: ignore

from src.evaluation.stats import (
    cochran_q_test,
    holm_correction,
    mcnemar_mde,
    mcnemar_pairwise,
)
from src.fusion.data_pipeline import build_fusion_dataset
from src.fusion.metadata import (
    ABLATION_CONFIGS,
    MetadataStats,
    build_metadata_matrix,
    build_metadata_vector,
    compute_metadata_stats,
    metadata_dims,
    save_metadata_contract,
)
from src.fusion.models import build_fusion_model, is_fusion_config


# =====================================================
# Fixtures comunes
# =====================================================


@pytest.fixture
def stats() -> MetadataStats:
    """Stats sinteticas: edad mean=30, std=12 (para Z-score deterministas)."""
    return MetadataStats(age_mean=30.0, age_std=12.0)


@pytest.fixture
def meta_df() -> pd.DataFrame:
    """Metadata sintetica (3 train + 1 con edad faltante)."""
    return pd.DataFrame(
        {
            "image_path": ["a.jpg", "b.jpg", "c.jpg", "d.jpg"],
            "age_months": [24.0, 36.0, 30.0, np.nan],
            "gender": ["M", "F", "m", "F"],
            "anemia": [1, 0, 1, 0],
        }
    )


@pytest.fixture
def synth_images(tmp_path: Path) -> List[Path]:
    """Crea 6 imagenes sinteticas JPG en disco."""
    rng = np.random.default_rng(42)
    paths: List[Path] = []
    for i in range(6):
        img = rng.integers(0, 256, (64, 64, 3), dtype=np.uint8)
        p = tmp_path / f"img_{i:03d}.jpg"
        tf.io.write_file(str(p), tf.io.encode_jpeg(img))
        paths.append(p)
    return paths


# =====================================================
# Tests: metadata dims
# =====================================================


class TestMetadataDims:
    @pytest.mark.parametrize(
        "config,dims", [("A0", 0), ("A1", 1), ("A2", 2), ("A3", 3)]
    )
    def test_dims_per_config(self, config, dims):
        assert metadata_dims(config) == dims

    def test_all_configs_registered(self):
        assert set(ABLATION_CONFIGS) == {"A0", "A1", "A2", "A3"}

    def test_invalid_config_raises(self):
        with pytest.raises(ValueError):
            metadata_dims("A9")


# =====================================================
# Tests: build_metadata_vector
# =====================================================


class TestMetadataVector:
    def test_a0_empty(self, stats):
        v = build_metadata_vector(24.0, "M", "A0", stats)
        assert v.shape == (0,)

    def test_a1_age_zscore(self, stats):
        v = build_metadata_vector(24.0, "M", "A1", stats)
        assert v.shape == (1,)
        assert v[0] == pytest.approx((24.0 - 30.0) / 12.0)  # -0.5

    def test_a2_gender_onehot(self, stats):
        vm = build_metadata_vector(24.0, "M", "A2", stats)
        vf = build_metadata_vector(24.0, "F", "A2", stats)
        assert vm.shape == (2,)
        assert list(vm) == [1.0, 0.0]  # [M, F]
        assert list(vf) == [0.0, 1.0]

    def test_a3_full_and_case_insensitive(self, stats):
        v = build_metadata_vector(42.0, "f", "A3", stats)  # 'f' -> 'F'
        assert v.shape == (3,)
        assert v[0] == pytest.approx((42.0 - 30.0) / 12.0)  # 1.0
        assert list(v[1:]) == [0.0, 1.0]

    def test_nan_age_imputed_zero(self, stats):
        v = build_metadata_vector(np.nan, "M", "A1", stats)
        assert v[0] == 0.0

    def test_dtype_float32(self, stats):
        v = build_metadata_vector(30.0, "M", "A3", stats)
        assert v.dtype == np.float32


# =====================================================
# Tests: build_metadata_matrix
# =====================================================


class TestMetadataMatrix:
    def test_matrix_shape_a3(self, meta_df, stats):
        m = build_metadata_matrix(meta_df, ["a.jpg", "b.jpg"], "A3", stats)
        assert m.shape == (2, 3)

    def test_matrix_a0_zero_cols(self, meta_df, stats):
        m = build_metadata_matrix(meta_df, ["a.jpg", "b.jpg"], "A0", stats)
        assert m.shape == (2, 0)

    def test_matrix_preserves_order(self, meta_df, stats):
        m = build_metadata_matrix(meta_df, ["b.jpg", "a.jpg"], "A1", stats)
        assert m[0, 0] == pytest.approx((36.0 - 30.0) / 12.0)  # b -> 0.5
        assert m[1, 0] == pytest.approx((24.0 - 30.0) / 12.0)  # a -> -0.5


# =====================================================
# Tests: compute_metadata_stats + contrato
# =====================================================


class TestMetadataStats:
    def test_compute_over_train_only(self, meta_df):
        # train = a,b,c (24,36,30); d (NaN) queda fuera del split
        s = compute_metadata_stats(meta_df, ["a.jpg", "b.jpg", "c.jpg"])
        assert s.age_mean == pytest.approx(30.0)  # (24+36+30)/3
        assert s.age_std > 0

    def test_save_contract_json(self, stats, tmp_path):
        out = save_metadata_contract(stats, tmp_path / "contract.json")
        assert out.exists()
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["age_mean"] == 30.0
        assert data["age_std"] == 12.0
        assert data["gender_categories"] == ["M", "F"]
        assert "encoding" in data  # contrato para Kotlin (ADR 0004)


# =====================================================
# Tests: modelo de fusion (weights=None, sin descargar ImageNet)
# =====================================================


class TestFusionModel:
    def test_a0_single_input_image_only(self):
        m = build_fusion_model("A0", input_shape=(96, 96, 3), weights=None)
        assert m.input_shape == (None, 96, 96, 3)
        assert m.output_shape == (None, 1)

    @pytest.mark.parametrize("config,dims", [("A1", 1), ("A2", 2), ("A3", 3)])
    def test_fusion_two_inputs(self, config, dims):
        m = build_fusion_model(config, input_shape=(96, 96, 3), weights=None)
        assert isinstance(m.input_shape, list)
        assert len(m.input_shape) == 2
        assert m.input_shape[0] == (None, 96, 96, 3)
        assert m.input_shape[1] == (None, dims)  # rama metadata
        assert m.output_shape == (None, 1)

    def test_is_fusion_config(self):
        assert not is_fusion_config("A0")
        assert is_fusion_config("A1")
        assert is_fusion_config("A2")
        assert is_fusion_config("A3")

    def test_invalid_config_raises(self):
        with pytest.raises(ValueError):
            build_fusion_model("A9", weights=None)


# =====================================================
# Tests: pipeline multi-input
# =====================================================


class TestFusionDataPipeline:
    def test_yields_image_metadata_label(self, synth_images):
        paths = [str(p) for p in synth_images]
        meta = np.random.default_rng(0).random((6, 3)).astype(np.float32)
        labels = [0, 1, 0, 1, 0, 1]
        ds = build_fusion_dataset(paths, meta, labels, target_size=(64, 64), batch_size=2)
        (img, m), y = next(iter(ds))
        assert img.shape == (2, 64, 64, 3)
        assert m.shape == (2, 3)
        assert y.shape == (2,)
        assert img.dtype == tf.float32
        # ADR 0012: pipeline entrega [0,255] crudo
        assert float(tf.reduce_max(img)) <= 255.0

    def test_rejects_a0_zero_dims(self, synth_images):
        paths = [str(synth_images[0])]
        meta = np.zeros((1, 0), dtype=np.float32)
        with pytest.raises(ValueError):
            build_fusion_dataset(paths, meta, [0])

    def test_rejects_misaligned(self, synth_images):
        paths = [str(p) for p in synth_images[:2]]
        meta = np.zeros((3, 3), dtype=np.float32)
        with pytest.raises(ValueError):
            build_fusion_dataset(paths, meta, [0, 1])


# =====================================================
# Tests: estadistica (McNemar / Holm / Cochran / power)
# =====================================================


class TestStats:
    def test_mcnemar_b_strictly_better(self):
        # A falla las primeras 10; B acierta todo -> B mejor, significativo
        correct_a = [0] * 10 + [1] * 10
        correct_b = [1] * 20
        r = mcnemar_pairwise(correct_a, correct_b, "A", "B")
        assert r.n10 == 10  # discordancia a favor de B
        assert r.n01 == 0   # discordancia a favor de A
        assert r.pvalue < 0.05

    def test_mcnemar_identical_pvalue_one(self):
        v = [1, 0, 1, 1, 0, 1, 0]
        r = mcnemar_pairwise(v, v)
        assert r.n01 == 0 and r.n10 == 0
        assert r.pvalue == pytest.approx(1.0)

    def test_mcnemar_misaligned_raises(self):
        with pytest.raises(ValueError):
            mcnemar_pairwise([1, 0, 1], [1, 0])

    def test_holm_correction_basic(self):
        reject, corrected = holm_correction([0.001, 0.04, 0.5], alpha=0.05)
        assert len(reject) == 3
        assert corrected[0] >= 0.001  # corregido >= crudo
        assert bool(reject[0]) is True  # p=0.001 sigue significativo tras Holm
        assert bool(reject[2]) is False  # p=0.5 no significativo

    def test_holm_empty(self):
        reject, corrected = holm_correction([])
        assert reject == [] and corrected == []

    def test_cochran_q_runs(self):
        rng = np.random.default_rng(0)
        mat = rng.integers(0, 2, (20, 3))
        stat, p = cochran_q_test(mat)
        assert stat >= 0.0
        assert 0.0 <= p <= 1.0

    def test_mcnemar_mde_keys(self):
        out = mcnemar_mde(n_total=102, alpha=0.05, power=0.80)
        assert out["n_total"] == 102.0
        assert "min_detectable_discordance_prop" in out
        assert "note" in out
        assert 0.5 < out["min_detectable_discordance_prop"] <= 1.0
