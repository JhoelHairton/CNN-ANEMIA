# OE2 - Tablas comparativas

## H2: Arquitectura x Cuantizacion (espacio RGB)

| Arquitectura | Nivel | Acc | F1 | AUC | Lat ms | MB |
|---|---|---|---|---|---|---|
| baseline_cnn | FP32 | 0.372 | 0.000 | 0.591 | 32.34 | 0.36 |
| baseline_cnn | FP16 | 0.372 | 0.000 | 0.591 | 27.76 | 0.18 |
| baseline_cnn | INT8 | 0.372 | 0.000 | 0.544 | 25.95 | 0.10 |
| efficientnet_v2b0 | FP32 | 0.726 | 0.788 | 0.844 | 18.76 | 22.34 |
| efficientnet_v2b0 | FP16 | 0.726 | 0.788 | 0.844 | 18.66 | 11.25 |
| efficientnet_v2b0 | INT8 | 0.726 | 0.803 | 0.795 | 29.28 | 6.81 |
| mobilenet_v3_small | FP32 | 0.784 | 0.838 | 0.819 | 1.41 | 3.58 |
| mobilenet_v3_small | FP16 | 0.784 | 0.838 | 0.819 | 1.26 | 1.84 |
| mobilenet_v3_small | INT8 | 0.598 | 0.631 | 0.630 | 5.36 | 1.18 |

## H1: Espacio de color (MobileNetV3-small, FP32)

| Espacio color | val_auc | Acc test | F1 test | AUC test |
|---|---|---|---|---|
| HSV | 0.871 | 0.794 | 0.837 | 0.875 |
| LAB | 0.842 | 0.726 | 0.785 | 0.829 |
| RGB | 0.904 | 0.784 | 0.838 | 0.819 |

_Generado por src.training.compare_
