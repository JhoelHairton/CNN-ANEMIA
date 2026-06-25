# ADR 0005: HiResCAM en lugar de Grad-CAM clásico

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE4

## Contexto

La versión preliminar usaba Grad-CAM (Selvaraju et al. 2017) como técnica XAI principal sobre la última capa convolucional de MobileNetV3. Una auditoría detectó dos problemas:

1. **Bug de implementación**: `BinaryScore(0.5)` con `penultimate_layer=-1` en `tf-keras-vis` apunta a la capa de sigmoid de salida, no a la última Conv2D del backbone, produciendo mapas degenerados.
2. **Limitación matemática conocida**: Grad-CAM puede destacar regiones que no contribuyen positivamente a la clase predicha. Para clasificación binaria sobre conjuntiva, donde el ROI ocupa casi toda la imagen, esto puede producir mapas poco discriminativos.

Draelos & Carin (2020) propusieron HiResCAM como variante matemáticamente más fiel que garantiza que el mapa explica exactamente la contribución a la clase predicha.

## Decisión

Reemplazar Grad-CAM clásico por **HiResCAM** implementado vía la librería `pytorch-grad-cam` (Jacob Gildenblat). Apuntar explícitamente a la última capa Conv2D del backbone MobileNetV3-small, no a la capa de sigmoid.

## Consecuencias

### Positivas
- Mapas matemáticamente más fieles a la contribución de cada región.
- Implementación con cambio de pocas líneas en `pytorch-grad-cam`.
- Misma latencia computacional que Grad-CAM clásico.
- Apoyo de la literatura reciente (Draelos & Carin 2020 + replicaciones 2022-2025).

### Negativas
- Ligeramente menos conocido que Grad-CAM en comunidad médica; requiere explicación en defensa.
- Migración menor del código existente.

### Neutras
- Otras alternativas (Score-CAM, Eigen-CAM, LRP) descartadas por latencia o por complejidad de implementación.

## Alternativas consideradas

- **Grad-CAM clásico**: rechazado por limitación matemática y bug de implementación detectado.
- **Score-CAM (Wang 2020)**: rechazado por ser ~50× más lento (requiere N forward passes).
- **Eigen-CAM**: rechazado por menor interpretabilidad clínica.
- **LRP (Layer-wise Relevance Propagation)**: viable pero requiere reglas específicas por capa; curva de aprendizaje alta.
- **B-cos networks (Böhle 2022)**: arquitectura intrínsecamente interpretable pero requiere re-entrenamiento desde cero.

## Referencias

- Draelos, R. L. & Carin, L. (2020). Use HiResCAM instead of Grad-CAM for faithful explanations of convolutional neural networks. arXiv:2011.08891.
- Selvaraju, R. R., et al. (2017). Grad-CAM. ICCV.
- pytorch-grad-cam: https://github.com/jacobgil/pytorch-grad-cam
- ADR 0006 (relacionado: Captum IG en lugar de SHAP).
