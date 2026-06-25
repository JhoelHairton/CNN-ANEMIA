# OE8 — Evaluacion consolidada

Test set: n=102.0. Significancia con correccion Holm (alpha=0.05).

## H1 — Espacio de color (Cochran Q + McNemar/Holm)

| Espacio | AUC | Acc | F1 |
|---|---|---|---|
| RGB | 0.8191 | 0.7843 | 0.8382 |
| HSV | 0.8754 | 0.7941 | 0.8372 |
| LAB | 0.8294 | 0.7255 | 0.7846 |

Cochran Q = 2.6875 (p=0.2609, n.s.).
- rgb vs hsv: p_holm=1.0 [n.s.]
- rgb vs lab: p_holm=0.6886 [n.s.]
- hsv vs lab: p_holm=0.6886 [n.s.]

**Mejor AUC con HSV (0.8754), pero las diferencias NO son estadisticamente significativas (Cochran Q p=0.2609; McNemar/Holm n.s.) con n=102: resultado coherente con el limite de potencia del dataset.**

## H2 — Cuantizacion (degradacion vs FP32)

- baseline_cnn_rgb: FP16 dAUC=-0.0004 (preserva), INT8 dAUC=-0.0473
- efficientnet_v2b0_rgb: FP16 dAUC=+0.0000 (preserva), INT8 dAUC=-0.0489
- mobilenet_v3_small_hsv: FP16 dAUC=-0.0004 (preserva), INT8 dAUC=-0.1513
- mobilenet_v3_small_lab: FP16 dAUC=-0.0013 (preserva), INT8 dAUC=-0.2215
- mobilenet_v3_small_rgb: FP16 dAUC=-0.0004 (preserva), INT8 dAUC=-0.1888

## Dimensiones del sistema

- **Explicabilidad (OE4)**: HiResCAM==Grad-CAM en ultima capa (GAP->Dense); IG concuerda con ablacion (edad>genero).
- **Integridad (OE6/7)**: cadena valida=True, tamper detectado=True, non-repudiation=True.
- **Usabilidad**: PENDIENTE (SUS (n>=12 sujetos humanos, Salamanca-Hervas 2020). No es codigo; requiere estudio de campo.)

## Recomendacion de despliegue
Edge: MobileNetV3-small en FP16 (~1.84 MB, ~1.3 ms) — preserva el AUC, mientras que INT8 degrada fuerte en esta arquitectura (ver H2). Mejor discriminacion global: HSV. EfficientNetV2B0 ofrece AUC similar con INT8 mas estable pero ~6x el tamano.
