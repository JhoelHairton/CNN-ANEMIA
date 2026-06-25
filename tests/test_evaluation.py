"""Tests unitarios de OE8 — consolidacion de evaluacion (funciones puras, sin TF).

La parte H1 (evaluate_h1_colorspace) es integracion (carga modelos reales) y se valida
ejecutando OE8; aqui se prueban las funciones de consolidacion/render con fixtures.
"""
from __future__ import annotations

import pytest

from src.evaluation.consolidate import (
    build_report,
    h2_findings,
    render_markdown,
    summarize_h2,
)

# Fixtures minimas que imitan la estructura de los JSON reales
COMPARISON = {
    "benchmarks": [
        {
            "run_name": "mobilenet_v3_small_rgb",
            "params": {"total": 939697},
            "test_metrics": [
                {"quant_level": "fp32", "auc": 0.8191, "size_mb": 3.575, "latency_ms_mean": 1.4},
                {"quant_level": "fp16", "auc": 0.8187, "size_mb": 1.841, "latency_ms_mean": 1.3},
                {"quant_level": "int8", "auc": 0.6303, "size_mb": 1.176, "latency_ms_mean": 5.4},
            ],
        }
    ]
}

H1 = {
    "hypothesis": "H1",
    "models": {
        "rgb": {"auc": 0.8191, "accuracy": 0.7843, "f1": 0.8382},
        "hsv": {"auc": 0.8754, "accuracy": 0.7941, "f1": 0.8372},
        "lab": {"auc": 0.8294, "accuracy": 0.7255, "f1": 0.7846},
    },
    "cochran_q": {"statistic": 2.0, "pvalue": 0.3679, "significant": False},
    "mcnemar_pairwise_holm": [
        {"comparison": "rgb vs hsv", "pvalue_holm": 1.0, "significant_holm": False,
         "discordance_a_better": 5, "discordance_b_better": 8, "pvalue_raw": 0.58},
    ],
    "power_analysis": {"n_total": 102.0},
    "conclusion": "Mejor AUC con HSV, pero diferencias n.s.",
}


class TestSummarizeH2:
    def test_delta_auc_vs_fp32(self):
        h2 = summarize_h2(COMPARISON)
        run = h2["mobilenet_v3_small_rgb"]
        assert run["fp32"]["delta_auc_vs_fp32"] == 0.0
        assert run["int8"]["delta_auc_vs_fp32"] == pytest.approx(round(0.6303 - 0.8191, 4))
        assert run["fp16"]["delta_auc_vs_fp32"] == pytest.approx(round(0.8187 - 0.8191, 4))

    def test_findings_mention_int8_and_fp16(self):
        f = h2_findings(summarize_h2(COMPARISON))
        assert len(f) == 1
        assert "INT8" in f[0] and "FP16" in f[0]


class TestBuildReport:
    def test_keys_and_dimensions(self):
        report = build_report(H1, COMPARISON, None, None, None, None)
        assert report["n_test"] == 102.0
        for k in (
            "dimension_1_discriminacion",
            "dimension_2_eficiencia",
            "dimension_3_explicabilidad",
            "dimension_4_integridad",
            "dimension_5_usabilidad",
            "recomendacion_despliegue",
        ):
            assert k in report
        assert report["dimension_5_usabilidad"]["status"] == "PENDIENTE"
        # explicabilidad/integridad None cuando faltan OE4/OE6/OE7
        assert report["dimension_3_explicabilidad"] is None

    def test_with_oe_artifacts(self):
        oe3 = {
            "configs": {"A0": {"test_auc": 0.8129, "test_f1": 0.82}},
            "mcnemar": [{"comparison": "A0 vs A1", "significant_holm": False}],
        }
        oe4 = {
            "cam_faithfulness": {"hirescam": {"deletion_auc_mean": 0.477}},
            "ig_metadata": {
                "importance_mean_abs": {"edad": 0.0142, "genero": 0.0111},
                "concordance_with_ablation": {"concordant": True},
                "completeness_error_mean": 7.8e-05,
            },
        }
        report = build_report(H1, COMPARISON, oe3, oe4, None, None)
        assert report["dimension_3_explicabilidad"]["ig_metadata"]["concordance_with_ablation"] is True
        assert report["dimension_1_discriminacion"]["H3_fusion"] is not None


class TestRenderMarkdown:
    def test_markdown_contains_sections(self):
        md = render_markdown(build_report(H1, COMPARISON, None, None, None, None))
        assert "# OE8" in md
        assert "H1" in md and "HSV" in md
        assert "Cochran Q" in md
        assert "PENDIENTE" in md
        assert "Recomendacion de despliegue" in md
