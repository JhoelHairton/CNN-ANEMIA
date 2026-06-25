# ADR 0013: EfficientNetV2B0 en lugar de EfficientNet-Lite0 (TF-Hub TF1)

- Fecha: 2026-05-28
- Estado: aceptado (reemplaza la eleccion de EfficientNet-Lite0 del ADR Ruta B y ADR 0001)
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE2

## Contexto

El diseno preliminar (Ruta B) eligio EfficientNet-Lite0 como segunda arquitectura
ligera, a cargar desde TensorFlow Hub:
`https://tfhub.dev/tensorflow/efficientnet/lite0/feature-vector/2`.

Al intentar entrenarlo con fine-tuning (`trainable=True`), TensorFlow lanzo:

```
ValueError: Setting hub.KerasLayer.trainable = True is unsupported when loading
from the TF1 Hub format.
```

El feature-vector de EfficientNet-Lite0 en TF-Hub esta en **formato TF1 Hub**, que
NO soporta fine-tuning (solo feature extraction con pesos congelados). Y por la
evidencia del ADR 0012, feature extraction puro no funciona para anemia conjuntival
(el modelo no discrimina; AUC ~0.5). Por tanto Lite0 desde ese Hub es inviable para
nuestro flujo.

## Decision

Reemplazar EfficientNet-Lite0 por **EfficientNetV2B0** de `tf.keras.applications`:

- Es TF2 nativo y soporta fine-tuning (`trainable=True`).
- Tiene `include_preprocessing=True` (normaliza [0,255] internamente, coherente con ADR 0012).
- Es una arquitectura eficiente, disenada por Google como evolucion de EfficientNet
  con mejor trade-off accuracy/latencia.
- Es cuantizable a INT8 con el mismo flujo PTQ del proyecto.

Se aplica la misma estrategia que MobileNetV3 (ADR 0012): fine-tuning con BatchNorm
congeladas para estabilidad con el dataset pequeno (474 train).

Cambios:
- `Architecture.EFFICIENTNET_LITE0` -> `Architecture.EFFICIENTNET_V2B0` (value "efficientnet_v2b0").
- `build_efficientnet_lite0` -> `build_efficientnet_v2b0`.
- `config.yaml`: bloque `efficientnet_v2b0` reemplaza `efficientnet_lite0`.
- Se elimina la dependencia de `tensorflow_hub` para esta arquitectura.

## Consecuencias

### Positivas

- La segunda arquitectura ligera ahora SI puede hacer fine-tuning, condicion necesaria
  para que aprenda la tarea (ADR 0012).
- Elimina la dependencia de TF-Hub (descarga externa, formato TF1 obsoleto).
- EfficientNetV2B0 es mas moderna que Lite0 (2021 vs 2020) y mantiene eficiencia edge.
- Coherente con el resto del stack (keras.applications, include_preprocessing).

### Negativas

- Divergencia respecto al SLR, que menciona "EfficientNet-Lite". Hay que documentarlo
  en la tesis: la eleccion de V2B0 se justifica por la inviabilidad tecnica del Lite0
  de TF-Hub (formato TF1 no fine-tuneable) en mayo 2026.
- EfficientNetV2B0 es ligeramente mas grande que Lite0; verificar que el .tflite INT8
  siga siendo viable para movil (objetivo < 5 MB).

### Neutras

- Si en el futuro aparece un EfficientNet-Lite0 en formato TF2 SavedModel fine-tuneable,
  puede reconsiderarse. Por ahora V2B0 es la opcion robusta.

## Alternativas consideradas

- **EfficientNet-Lite0 con feature extraction (trainable=False)**: rechazada; ADR 0012
  demostro que feature extraction puro no discrimina anemia (AUC ~0.5).
- **EfficientNetB0 de keras.applications**: viable y fine-tuneable, pero V2B0 tiene mejor
  trade-off accuracy/latencia y es la version recomendada actual.
- **MobileNetV2 como segunda arquitectura**: posible, pero se aleja mas del SLR que
  menciona EfficientNet; V2B0 mantiene la familia EfficientNet.
- **Convertir el SavedModel TF1 a TF2**: complejo y fragil; no vale la pena.

## Referencias

- Tan & Le (2021). EfficientNetV2: Smaller Models and Faster Training. ICML.
- keras.applications EfficientNetV2: https://keras.io/api/applications/efficientnet_v2/
- TF-Hub TF1 trainable limitation: https://www.tensorflow.org/hub/migration_tf2
- ADR 0012 (feature extraction + preprocessing interno).
- ADR 0001 (eleccion preliminar de arquitecturas).
