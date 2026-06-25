"""OE4: XAI con HiResCAM + Integrated Gradients (TF-nativo) + metricas de fidelidad.

ADR 0005: HiResCAM en lugar de Grad-CAM clasico (Draelos & Carin 2020).
ADR 0006: Integrated Gradients en lugar de SHAP DeepExplainer (Sundararajan 2017).
ADR 0014: implementacion TF-nativa (no pytorch-grad-cam/Captum) por coherencia con el
modelo de produccion Keras/TFLite (explicar una copia PyTorch invalidaria la XAI).
"""
from src.xai.cam import build_grad_model, explain_cam, get_feature_layer_name
from src.xai.integrated_gradients import (
    aggregate_attributions,
    completeness_error,
    concordance_with_ablation,
    integrated_gradients,
    integrated_gradients_batch,
)
from src.xai.metrics import (
    aggregate_faithfulness,
    deletion_curve,
    faithfulness,
    insertion_curve,
    make_predict_fn,
    sparseness_gini,
)
from src.xai.overlay import overlay_heatmap, save_panel

__all__ = [
    "build_grad_model",
    "explain_cam",
    "get_feature_layer_name",
    "integrated_gradients",
    "integrated_gradients_batch",
    "completeness_error",
    "aggregate_attributions",
    "concordance_with_ablation",
    "make_predict_fn",
    "faithfulness",
    "deletion_curve",
    "insertion_curve",
    "sparseness_gini",
    "aggregate_faithfulness",
    "overlay_heatmap",
    "save_panel",
]
