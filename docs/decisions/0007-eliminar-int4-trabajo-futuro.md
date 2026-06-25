# ADR 0007: Eliminar INT4 del estudio principal; mover a trabajo futuro

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE2

## Contexto

La hipótesis H2 original declaraba que INT4 presenta degradación > 5% vs FP32. El código preliminar intentaba producir un modelo INT4 usando los flags `EXPERIMENTAL_SPARSITY` + `EXPERIMENTAL_TFLITE_BUILTINS_ACTIVATIONS_INT16_WEIGHTS_INT8` en TFLite 2.15.

Una auditoría detectó que esos flags NO producen INT4:
- `EXPERIMENTAL_SPARSITY` es pruning estructural, no cuantización a 4 bits.
- El OpsSet referenciado es INT16 activations + INT8 weights, mayor precisión que INT8 estándar.

**TensorFlow Lite 2.15 no soporta INT4 estándar nativamente** para CNN binarias. El soporte INT4 weight-only existe experimentalmente en **AI Edge Quantizer / LiteRT** (Google 2024), pero requiere migración del stack.

## Decisión

1. **Eliminar INT4 de H2** del estudio principal.
2. Evaluar la tabla comparativa con **3 niveles: FP32, FP16, INT8** (3 arquitecturas × 3 niveles = 9 configuraciones).
3. Mencionar INT4 explícitamente como **trabajo futuro** vía AI Edge Quantizer en la sección de Recomendaciones del PPI.

## Consecuencias

### Positivas
- H2 reformulada es comprobable con el stack declarado (TFLite 2.15).
- 9 configuraciones es estadísticamente más manejable que 12 (menos corrección por múltiples comparaciones).
- Evita reporte de resultados ficticios o no reproducibles.

### Negativas
- La tabla comparativa pierde 3 configuraciones (1 arquitectura × INT4).
- El argumento "evaluación de cuantización multinivel" se debilita levemente.

### Neutras
- Romero & Beauchamp (2026), antecedente directo, también solo evalúa FP32 / FP16 / INT8 efectivamente.

## Alternativas consideradas

- **Mantener INT4 con flags incorrectos**: rechazado por imposibilidad de comprobar la hipótesis honestamente.
- **Migrar a AI Edge Quantizer (LiteRT) ahora**: rechazado por estabilidad insuficiente para tesis de pregrado en mayo 2026; mejor esperar y dejar como trabajo futuro.
- **Quantization-Aware Training (QAT) con cuantización custom**: rechazado por complejidad operativa (entrenamiento desde cero) sin garantía de mejora.

## Referencias

- TFLite Quantization Spec: https://www.tensorflow.org/lite/performance/quantization_spec
- AI Edge Quantizer (LiteRT): https://ai.google.dev/edge/litert/models/quantization
- Romero, S. A. C. & Beauchamp, W. (2026). Performance Analysis of Post-Training Quantization. LNNS.
- ADR 0001 (relacionado: stack TFLite 2.15).
