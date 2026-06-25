"""OE2: Entrenamiento de CNN ligeras y cuantizacion PTQ multinivel.

Arquitecturas (factory en models.py):
    - MobileNetV3-small (include_preprocessing=True; ADR 0012 — el pipeline entrega [0,255])
    - EfficientNetV2B0 (keras.applications; ADR 0013 — reemplaza Lite0, no fine-tuneable)
    - CNN baseline desde cero (control)

Cuantizacion (quantization.py):
    - FP32 (original)
    - FP16 (target_spec.supported_types = [tf.float16])
    - INT8 (representative_dataset, inference_input_type=uint8)
    - INT4: ADR 0007 -> NO se implementa; trabajo futuro via AI Edge Quantizer

Resultado: tabla 3 x 3 = 9 configuraciones evaluadas (benchmark.py).
"""
from src.training.models import (
    Architecture,
    build_baseline_cnn,
    build_efficientnet_v2b0,
    build_mobilenet_v3_small,
    build_model,
)

__all__ = [
    "Architecture",
    "build_baseline_cnn",
    "build_efficientnet_v2b0",
    "build_mobilenet_v3_small",
    "build_model",
]
