# ADR 0014: HiResCAM e Integrated Gradients TF-nativos en lugar de pytorch-grad-cam/Captum

- Fecha: 2026-05-30
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE4
- Supersede (parcialmente): la **librería** elegida en ADR 0005 y ADR 0006 (NO el método)

## Contexto

ADR 0005 decidió usar **HiResCAM** (Draelos & Carin 2020) y propuso implementarlo vía
`pytorch-grad-cam`. ADR 0006 decidió usar **Integrated Gradients** (Sundararajan 2017) y
propuso implementarlo vía **Captum** (PyTorch oficial de Meta AI). Ambas librerías exigen
un `torch.nn.Module`.

Sin embargo, decisiones posteriores fijaron el modelo de **producción** en Keras/TensorFlow:
- ADR 0012: fine-tuning con `include_preprocessing=True` (preprocesamiento interno Keras).
- ADR 0013: backbone `MobileNetV3Small`/`EfficientNetV2B0` de `keras.applications`.
- El despliegue en Android es **TFLite** (cuantización PTQ FP32/FP16/INT8, OE2).

Para usar `pytorch-grad-cam`/Captum habría que **convertir el modelo Keras a PyTorch**.
Esa conversión:
1. Es frágil (capas `Rescaling`/`Normalization` internas, hard-swish, BN congeladas) y no
   tiene una ruta canónica fiable Keras→PyTorch para MobileNetV3 con preprocesamiento.
2. **Invalida científicamente la explicación**: las atribuciones se calcularían sobre un
   modelo *distinto* (la copia PyTorch) al que realmente se despliega (el TFLite). Una XAI
   solo es válida si explica EXACTAMENTE el modelo evaluado y desplegado.

HiResCAM e Integrated Gradients son **algoritmos definidos matemáticamente**, independientes
de la librería: HiResCAM = `ReLU(Σ_k (∂y/∂A_k) ⊙ A_k)` sobre el mapa de la última capa
convolucional; IG = `(x − x') · ∫₀¹ ∂F(x' + α(x−x'))/∂x dα`. Ambos se calculan con
`tf.GradientTape` en pocas líneas.

## Decisión

Implementar **HiResCAM** y **Grad-CAM** (comparación) e **Integrated Gradients**
**nativamente en TensorFlow** (`tf.GradientTape`), operando sobre el MISMO modelo Keras
entrenado (`.h5`) del que derivan los `.tflite` desplegados.

- HiResCAM/Grad-CAM apuntan al mapa de características final del backbone
  `MobilenetV3small` (salida 7×7×576, la que alimenta el GAP) — equivalente a "la última
  capa convolucional" del ADR 0005, NO la sigmoid.
- IG opera sobre el input `metadata` (3 dims: edad Z-score + género one-hot) del modelo de
  fusión A3, con baseline cero (edad media + sin género), verificando el axioma de
  *completeness*.
- La evaluación cuantitativa usa **Quantus** (soporta TF) cuando su API lo permite, y
  métricas nativas de fidelidad **deletion/insertion AUC** (Petsiuk 2018) como base robusta.

## Consecuencias

### Positivas
- La XAI explica el modelo REAL (Keras→TFLite), no una copia: validez científica preservada.
- Sin dependencia de conversión Keras→PyTorch (elimina una fuente de bugs sutiles).
- Mismo método y mismas garantías matemáticas que ADR 0005/0006 (no cambia la tesis).
- `tf.GradientTape` permite IG con verificación explícita de completeness.

### Negativas
- Implementación propia (≈200 líneas) en vez de librería de terceros → más tests propios.
- HiResCAM no viene "de fábrica"; se valida contra Grad-CAM en los tests.

### Neutras
- Captum/torch siguen instalados en la imagen `ml`; quedan disponibles para una
  reimplementación PyTorch futura si el modelo migrara de framework.
- La triangulación IG↔ablación (Spearman, ADR 0006) se mantiene idéntica.

## Nota empírica (OE4, 2026-05-30)

Al ejecutar OE4 se observó que **HiResCAM y Grad-CAM producen mapas idénticos** sobre la
última capa de características (deletion 0.477 vs 0.477, insertion 0.420 vs 0.420). Esto
**no es un bug**: es una propiedad matemática esperada. Cuando la cabeza del clasificador es
`GlobalAveragePooling2D → Dense` (nuestro caso: backbone → GAP → Dropout → Dense), el
gradiente del score respecto al mapa de características es **espacialmente uniforme por
canal**: `∂y/∂A_ijc = w_c / (H·W)`. Entonces el promedio espacial de Grad-CAM y el producto
elemento-a-elemento de HiResCAM coinciden exactamente. Draelos & Carin (2020) ya señalan que
HiResCAM = Grad-CAM en la capa inmediatamente anterior a un GAP+FC; la ventaja de fidelidad
de HiResCAM aparece solo en **capas intermedias**.

Implicaciones para la tesis:
- En la última capa convolucional, ambos métodos son equivalentes y fieles aquí; la elección
  de HiResCAM (ADR 0005) no perjudica y se justifica al explicar capas más profundas.
- La fidelidad moderada (deletion ~0.48, insertion ~0.42) es coherente con el contexto del
  ADR 0005: el ROI (conjuntiva) ocupa casi toda la imagen, por lo que la saliencia a nivel de
  píxel es intrínsecamente menos discriminativa.
- Trabajo futuro: generar HiResCAM en una capa intermedia para mostrar empíricamente la
  divergencia con Grad-CAM.

**Triangulación IG↔ablación (ADR 0006) confirmada**: Integrated Gradients sobre la metadata
ordena `edad > género` (|IG| 0.0142 vs 0.0111), concordante con la ablación A0-A3
(ΔAUC edad +0.026 vs género +0.007). El error de completeness fue ~8·10⁻⁵ (axioma validado).

## Alternativas consideradas

- **Convertir Keras→PyTorch y usar Captum/pytorch-grad-cam**: rechazado por fragilidad y,
  sobre todo, porque explicaría un modelo distinto al desplegado (invalida la XAI).
- **tf-explain / tf-keras-vis**: tf-keras-vis tiene el bug de `penultimate_layer` ya
  detectado (ADR 0005); además no implementa HiResCAM. Descartadas.
- **Mantener PyTorch como framework de producción**: rechazado; rompería ADR 0012/0013 y
  el pipeline TFLite/edge ya validado en OE2.

## Referencias

- Draelos, R. L. & Carin, L. (2020). Use HiResCAM instead of Grad-CAM. arXiv:2011.08891.
- Sundararajan, M., Taly, A., Yan, Q. (2017). Axiomatic Attribution for Deep Networks. ICML.
- Petsiuk, V., Das, A., Saenko, K. (2018). RISE: Randomized Input Sampling for Explanation. BMVC.
- Hedström et al. (2023). Quantus: An Explainable AI Toolkit. JMLR.
- ADR 0005 (HiResCAM), ADR 0006 (Captum IG), ADR 0012, ADR 0013.
