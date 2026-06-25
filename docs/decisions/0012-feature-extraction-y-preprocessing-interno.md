# ADR 0012: Feature extraction + preprocessing interno para transfer learning estable

- Fecha: 2026-05-28
- Estado: aceptado (corrige parcialmente ADR Ruta B preliminar sobre include_preprocessing)
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE2

## Contexto

El primer entrenamiento real de MobileNetV3-small sobre los 474 imagenes de train del
CP-AnemiC revelo dos problemas en la configuracion preliminar (`include_preprocessing=False`
+ `trainable_backbone=True`):

1. **Falso buen resultado por leak de BatchNorm.** Con el backbone descongelado y
   `training=True` hardcodeado en la llamada funcional, las capas BatchNorm usaban
   estadisticas del batch tambien durante la validacion. Esto producia val_auc = 0.87,
   pero era un artefacto: las BN no usaban moving averages, sino stats del batch de val
   (leak sutil). Ademas, ese grafo no convertia a TFLite (error FusedBatchNormV3
   is_training=true, neither custom nor flex op).

2. **Colapso al corregir el flag.** Al quitar `training=True` (correcto para conversion),
   el val_auc cayo a 0.55 (peor que la clase mayoritaria). Causas combinadas:
   - Backbone descongelado + solo 474 imagenes -> BatchNorm inestables; las moving
     averages no se estabilizan con tan pocos datos y lr=1e-4.
   - `include_preprocessing=False` implica que el modelo espera input en [-1, 1], pero
     el pipeline entregaba [0, 1] (rango incorrecto para MobileNetV3).

Evidencia (entrenamiento GPU, 50 epocas, EarlyStopping val_auc):

| Configuracion | val_auc | Convierte TFLite |
|---|---|---|
| backbone trainable + training=True hardcoded | 0.87 (leak) | No |
| backbone trainable + sin training flag + [0,1] | 0.55 | Si |

## Decision

Adoptar la practica estandar de transfer learning de Keras para datasets pequenos:

1. **`include_preprocessing=True`** en MobileNetV3-small: el modelo normaliza
   internamente [0, 255] -> [-1, 1] con la formula correcta. El pipeline entrega
   imagenes en [0, 255] crudo. Una sola normalizacion, rango correcto.

2. **`trainable_backbone=False` por defecto (feature extraction).** El backbone
   preentrenado en ImageNet actua como extractor de features fijo; las BatchNorm usan
   las moving stats de ImageNet (estables). Solo se entrena la cabeza Dense.
   El fine-tuning completo queda disponible como opcion (`trainable_backbone=True`)
   para una etapa posterior con lr bajo y, idealmente, mas datos.

3. **Cada arquitectura normaliza internamente:**
   - MobileNetV3-small: `include_preprocessing=True`.
   - baseline_cnn: capa `Rescaling(1/255)` al inicio.
   - EfficientNet-Lite0 (TF-Hub): el feature-vector espera [0,1]; se documenta
     en su builder.

4. **El pipeline `data_pipeline.py` entrega [0, 255]** (float32 crudo para training,
   uint8 para INT8). Esto elimina el bug de doble normalizacion y de rango.

## Consecuencias

### Positivas

- Resultado honesto y reproducible (sin leak de BatchNorm).
- El grafo convierte a TFLite FP32/FP16/INT8 sin errores.
- Feature extraction es estable con 474 imagenes; entrena en segundos por epoca en GPU.
- Una sola fuente de verdad para la normalizacion: dentro de cada modelo.
- Coherente con el tutorial oficial de transfer learning de Keras.

### Negativas

- Feature extraction puede dar accuracy techo mas bajo que un fine-tuning bien hecho.
  Mitigacion: ofrecer two-stage fine-tuning (cabeza primero, luego ultimas capas con
  lr=1e-5) como experimento adicional si el techo de feature extraction es insuficiente.
- El ADR Ruta B preliminar afirmaba `include_preprocessing=False` para "evitar doble
  normalizacion". Este ADR lo corrige: el problema de doble normalizacion se evita
  haciendo que el pipeline NO normalice (entrega [0,255]) y el modelo SI normalice una vez.

### Neutras

- Los tests se actualizaron: el pipeline ahora entrega [0,255]; el test de MobileNet
  verifica feature extraction (entrenables << total) en lugar de ausencia de rescaling.

## Alternativas consideradas

- **Mantener include_preprocessing=False + normalizar a [-1,1] en el pipeline**:
  funcionaria para MobileNetV3 pero acopla el pipeline a la arquitectura. Cada modelo
  espera un rango distinto; mejor que cada modelo se encargue de su normalizacion.
- **Fine-tuning completo desde el inicio**: rechazado por inestabilidad con 474 imagenes.
- **Two-stage fine-tuning ahora**: se pospone; primero validar feature extraction como
  baseline solido. Queda como trabajo de optimizacion (puede subir el techo de accuracy).

## Referencias

- Keras Transfer Learning Guide: https://keras.io/guides/transfer_learning/
- Howard et al. (2019). Searching for MobileNetV3. ICCV.
- ADR 0007 (INT4 trabajo futuro): contexto de cuantizacion.
- ADR 0011 (umbrales QC): otro ajuste empirico sobre el dataset real.
- Evidencia: results/reports/mobilenet_v3_small_rgb_benchmark.json
