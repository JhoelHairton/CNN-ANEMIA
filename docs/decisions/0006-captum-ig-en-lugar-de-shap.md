# ADR 0006: Captum Integrated Gradients en lugar de SHAP DeepExplainer

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE4

## Contexto

La versión preliminar usaba `shap.DeepExplainer` para explicar la contribución de las covariables (edad, género) del módulo de fusión. Esta técnica tiene caveats conocidos:

1. Es una aproximación de DeepLIFT, no SHAP exacto.
2. Inestable con baseline mal elegido.
3. La comunidad migra a Captum (PyTorch oficial Meta AI) desde 2023.

Adicionalmente, con solo 2 features (edad, género one-hot 2 dims), SHAP es overkill: una regresión logística con PDP daría información equivalente con menor complejidad.

## Decisión

Reemplazar `shap.DeepExplainer` por **Captum Integrated Gradients** (Sundararajan et al. 2017) sobre el módulo de fusión.

## Consecuencias

### Positivas
- Implementación oficial PyTorch (Meta AI), mantenimiento activo.
- Matemáticamente fundamentado en axiomas (completeness, sensitivity, implementation invariance).
- Más rápido y estable que SHAP DeepExplainer.
- Compatible con Quantus para evaluación cuantitativa.

### Negativas
- Cambio de stack: requiere PyTorch instalado en el contenedor `ml` (~500 MB adicionales en la imagen).
- Persona A debe aprender la API de Captum (~2-4 horas).

### Neutras
- Triangulación: comparar el ranking de Captum IG con los resultados del estudio de ablación A0-A3. Esperar concordancia (Spearman rank correlation significativa).

## Alternativas consideradas

- **shap.DeepExplainer**: rechazado por inestabilidad documentada.
- **Captum DeepLift**: viable pero IG tiene mejores garantías matemáticas.
- **Captum GradientShap**: alternativa válida; IG elegida por simplicidad de baseline.
- **Regresión logística + PDP**: complementaria, no sustituta. Se usará también para visualización.
- **Permutation Importance**: descartada por costo computacional con re-entrenamiento.

## Referencias

- Sundararajan, M., Taly, A., Yan, Q. (2017). Axiomatic Attribution for Deep Networks. ICML.
- Captum library: https://captum.ai/
- Hedström et al. (2023). Quantus: An Explainable AI Toolkit. JMLR.
- ADR 0005 (relacionado: HiResCAM).
