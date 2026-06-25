# ADR 0019: Implementar validación cruzada estratificada 5-fold (en lugar de retirar la afirmación)

- Fecha: 2026-06-02
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE8

## Contexto

La auditoría (hallazgos C3, C5, A4, A6, A11) detectó una **incoherencia entre el discurso y el
código**: tanto `config.yaml` (`evaluation.cross_validation: n_splits: 5`, `stratify_by:
[anemia, age_bin, gender]`, y `power_analysis.expected_mde_h: 0.45 "con n=142/fold"`) como la
metodología de la tesis afirman una **validación cruzada estratificada 5-fold (n≈142/fold)** que el
código **nunca ejecuta**. La implementación real (`src/preprocessing/partition.py`) usa una **única
partición holdout estratificada** train/val/test = **474/102/102** con `seed=42`; un `grep` por
`StratifiedKFold|KFold|n_splits|cross_val|fold` en `src/` no encuentra ninguna implementación de
CV, y `data/processed/partition.json` confirma el split único.

En consecuencia, **todas las métricas reportadas** (`results/reports/*.json`, p.ej.
`oe8_evaluation.json`) provienen del **test holdout único** (`n_test = 102`). El propio
`power_analysis` real del JSON ya reconoce esta limitación: con `n_total = 102` y
`n_discordant_expected ≈ 30,6`, McNemar solo detecta con potencia 0,8 si el mejor modelo gana
`min_detectable_discordance_prop ≈ 0,745` de las discordancias. El número "142/fold" del `config.yaml`
ni siquiera corresponde a la realidad (no hay folds; el test real es 102).

La auditoría plantea dos salidas (su recomendación para C5):
- **(A)** Implementar realmente `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` y
  reportar media ± DE por fold (lo que el `config.yaml` y el power analysis prometen).
- **(B)** Mantener el holdout único y **retirar** `cross_validation` de `config.yaml`, corrigiendo el
  power analysis a `n=102` y asegurando que tesis/short-paper no afirmen CV.

Con un dataset pequeño (n=710; test de solo 102), la opción A **reduce la varianza del estimador** y
es la correcta para una tesis; además evita degradar una afirmación metodológica ya presente en el
discurso. Por el principio del proyecto de **implementar bien en lugar de eliminar**, se elige A.

## Decisión

1. **Implementar validación cruzada estratificada 5-fold real** como modo de evaluación, en lugar de
   retirar la afirmación del `config.yaml` y de la metodología.
2. La CV usará `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` estratificando por
   `config.yaml → evaluation.cross_validation.stratify_by` (`[anemia, age_bin, gender]`), de forma
   coherente con la estratificación del holdout (`src/preprocessing/partition.py`).
3. **Esquema:** mantener el **test holdout** (102) como conjunto de prueba final intacto y aplicar la
   5-fold CV sobre el conjunto de desarrollo (train+val = 576) para estimar el desempeño con
   media ± DE por fold. Así se conservan los resultados holdout ya publicados y se **añade** la
   evidencia de CV, sin invalidar lo existente.
4. **Reportar** por modelo/color-space la media ± DE de las métricas primarias (AUC, F1, accuracy)
   a través de los 5 folds, además del valor holdout, en `results/reports/` y en la tesis.
5. **Corregir** la nota de `power_analysis` para que el MDE se exprese sobre el `n` efectivo del
   esquema elegido (el de CV cuando se reporte CV; el holdout `n=102` cuando se reporte holdout), sin
   afirmar "n=142/fold" salvo que el reparto real lo produzca.
6. **Coherencia documental:** la metodología de la tesis y el `config.yaml` describen la CV tal como
   queda implementada; mientras la CV no se haya **ejecutado**, el texto debe marcarla como
   *en curso / pendiente de ejecución*, NO presentar cifras de fold inexistentes (regla del proyecto:
   no inventar resultados).

> **Estado de implementación.** Este ADR fija la **decisión y el contrato**; la **implementación del
> código** (`StratifiedKFold` en `src/`) y la **re-ejecución** que genera los JSON de CV corresponden
> a los componentes ML/Metodología y al pipeline de evaluación.
>
> `\TODO(OE8-CV)`: implementar `StratifiedKFold(5, shuffle=True, random_state=42)` sobre el conjunto
> de desarrollo, re-ejecutar la evaluación y poblar `results/reports/` con la media ± DE por fold.
> Hasta entonces, **no** rellenar cifras de fold en tesis/paper. Si por coste computacional se
> decidiera finalmente NO ejecutar la CV, este ADR debería **reemplazarse** por uno que adopte
> explícitamente la opción (B) (holdout único + corrección de `config.yaml` y metodología).

## Consecuencias

### Positivas

- Elimina la incoherencia "el texto promete más que el código" sin degradar la afirmación
  metodológica: el discurso queda **respaldado por implementación**.
- Estimación de desempeño con **menor varianza** (media ± DE por fold), apropiada para n pequeño.
- Conserva intactos los resultados holdout ya reportados (se **añade** CV, no se reemplaza).
- `config.yaml` pasa a ser fuente de verdad ejecutable de su propia sección `cross_validation`.

### Negativas

- **Coste computacional**: 5 entrenamientos por configuración/color-space en lugar de uno.
- Requiere **re-ejecutar** el pipeline de evaluación y regenerar artefactos/figuras.
- El determinismo de ops GPU sigue desactivado (ADR 0012), por lo que las métricas por fold deben
  reportarse con su DE y entenderse como reproducibles **por semilla**, no bit-exact.

### Neutras

- El test holdout (102) se mantiene como conjunto final; la CV es un estimador complementario sobre el
  conjunto de desarrollo, no un reemplazo del holdout.
- La estratificación por `[anemia, age_bin, gender]` reutiliza la lógica ya validada del holdout.

## Alternativas consideradas

- **Opción B — retirar `cross_validation` de `config.yaml` y describir solo el holdout**: rechazada
  como decisión primaria porque degrada una afirmación metodológica útil y la opción A es preferible
  con n pequeño; se conserva como **plan de contingencia** documentado (ver nota de implementación) si
  el coste de ejecutar la CV resultara inviable.
- **K distinto (3-fold o 10-fold)**: rechazado — 5-fold es lo declarado en `config.yaml` y un
  compromiso estándar entre sesgo y varianza para este tamaño de muestra.
- **CV anidada (nested CV) para selección de hiperparámetros**: fuera de alcance; los hiperparámetros
  ya están fijados por ADRs previos (0012/0013/0016) y la CV aquí es para **estimar desempeño**, no
  para tunear.

## Referencias

- Hallazgos de auditoría (2026-06-02): C3, C5, A4, A6, A11 — CV 5-fold declarada pero no implementada.
- `config.yaml` (`evaluation.cross_validation`, `power_analysis`); `results/reports/oe8_evaluation.json`
  (`power_analysis`: `n_total = 102`, `n_discordant_expected = 30,6`,
  `min_detectable_discordance_prop = 0,745`).
- `src/preprocessing/partition.py` (partición estratificada holdout 474/102/102, seed=42).
- ADR 0012 (BatchNorm congeladas / determinismo de ops GPU), ADR 0013 (backbones), ADR 0016
  (sin data augmentation).
- Pedregosa et al. (2011). scikit-learn: `StratifiedKFold`. JMLR.
