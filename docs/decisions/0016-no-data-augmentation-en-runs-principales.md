# ADR 0016: No aplicar data augmentation en los runs principales (OE2/OE3/OE8)

- Fecha: 2026-05-31
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE2, OE3, OE8

## Contexto

Una auditoría detectó que el módulo `src/preprocessing/augmentation.py` (rotación ≤10°, flip
horizontal, brillo/contraste ±10%, **sin** augmentaciones cromáticas) está definido y probado,
pero **el flujo de entrenamiento real nunca lo conecta**: `src/training/run.py` (OE2) y
`src/fusion/ablation.py` (OE3) llaman a `build_dataset(...)` **sin** pasar `augment_fn`, por lo
que `augment_fn=None` y no se aplica augmentación. El paquete y `config.yaml` la anunciaban como
un paso del pipeline, creando una discrepancia entre lo documentado y lo ejecutado.

## Decisión

**No aplicar data augmentation en los experimentos principales** (la matriz de OE2, la ablación
de OE3 y la evaluación de OE8). El módulo `augmentation.py` se conserva, documentado y probado,
como **trabajo futuro**.

Razones:
1. El objetivo de OE2/OE3 es una **comparación justa y reproducible** entre arquitecturas,
   niveles de cuantización y configuraciones de fusión — no maximizar el AUC absoluto. Añadir
   augmentación introduce varianza que dificulta atribuir diferencias a la variable de interés.
2. Se usa **transfer learning** con backbones preentrenados en ImageNet, que ya aportan
   invarianzas; con un test de n=102 el efecto de la augmentación sería difícil de demostrar
   significativamente (coherente con el límite de potencia ya documentado).
3. Las imágenes CP-AnemiC son conjuntivas segmentadas con orientación consistente.

Activar la augmentación obligaría a **re-entrenar todos los modelos y re-validar todos los
números** ya etiquetados (v0.2–v0.8), lo cual está fuera del alcance actual.

## Consecuencias

### Positivas
- Los resultados ya validados (OE2/OE3/OE4/OE8) se mantienen sin necesidad de re-ejecución.
- Comparación entre configuraciones más limpia (menos varianza).
- **Honestidad**: la documentación deja de afirmar que hay augmentación cuando no la hay.

### Negativas
- El AUC podría no ser óptimo (la augmentación a veces ayuda con datasets pequeños).
- `augmentation.py` solo se ejercita en tests unitarios, no en el run real.

### Neutras
- La regla de "no augmentación cromática" (la señal es la palidez) sigue siendo válida y
  relevante si en el futuro se cablea el módulo.

## Alternativas consideradas

- **Cablear la augmentación y re-entrenar todo**: rechazado por ahora — invalidaría los números
  ya validados y exige re-validación costosa (re-correr OE2/OE3/OE8). Queda como trabajo futuro
  explícito (re-entrenar con augmentación y comparar si mejora el AUC).
- **Eliminar `augmentation.py`**: rechazado — es trabajo futuro legítimo, está probado y codifica
  la decisión no trivial de qué augmentaciones son seguras para esta tarea.

## Referencias

- ADR 0012 (preprocesamiento interno / fine-tuning con BN congeladas).
- Hallazgo de auditoría (2026-05-31): `augment_fn` nunca pasado en run.py/ablation.py.
- Howard & Gugger (2020), prácticas de augmentación en imagen médica.
