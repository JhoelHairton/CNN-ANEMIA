# ADR 0011: Ajustar umbral de subexposicion del control de calidad al dataset real CP-AnemiC

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE1

## Contexto

Los umbrales originales del control de calidad provienen de Fuentes-Beingolea et al. (2025):

- Varianza del Laplaciano ≥ 100 (enfoque).
- Sobreexposicion ≤ 5% (pixeles con V > 250 en HSV).
- Subexposicion ≤ 10% (pixeles con V < 20 en HSV).

Al aplicarlos sobre las 710 imagenes reales del CP-AnemiC, el resultado fue:

| Métrica | Min | Mediana | p95 | Max |
|---|---|---|---|---|
| Varianza Laplaciano | 213 | 1899 | n/d | 6899 |
| Sobreexposicion (%) | 0.0 | 0.0 | 4.83 | 21.57 |
| Subexposicion (%) | 52.2 | 73.3 | 83.2 | 91.5 |

**Cero de las 710 imágenes** pasaba el filtro de subexposicion ≤ 10%. La razon: las imagenes de CP-AnemiC NO son ROI recortada de conjuntiva pura. Incluyen el parpado completo, la piel circundante, pestañas y sombras — todo naturalmente oscuro (V < 20 en HSV). Fuentes-Beingolea 2025 reporta umbrales pensados para imagenes ya recortadas a la conjuntiva.

Aplicar el umbral original sin ajuste descartaria todo el dataset, lo cual seria un error de diseño, no una decision metodologica defendible.

## Decision

Mantener los umbrales originales para los dos criterios donde aplican:

- Varianza Laplaciano ≥ 100 (todas las imagenes pasan; el filtro queda como salvaguarda).
- Sobreexposicion ≤ 5%.

Ajustar el umbral de subexposicion de 10% a **90%**, calibrado con el percentil 99 del dataset (p99 ≈ 88.3%). Esto descarta solo casos extremos donde la imagen es practicamente toda negra (probablemente errores de captura) sin sacrificar la mayoria de muestras validas.

El ajuste se hace en `config.yaml` -> `preprocessing.quality_thresholds.underexposure_max_pct: 90.0`.

## Consecuencias

### Positivas

- Las 710 imagenes reales del dataset pasan el control de calidad como un conjunto operativo.
- El umbral sigue siendo defendible: descarta extremos sin invalidar fotografias clinicamente utilizables.
- La decision queda documentada y reproducible. El umbral es declarado en `config.yaml`.
- El criterio de sobreexposicion mantiene su umbral original (5%), filtra correctamente con p95 = 4.83%.

### Negativas

- El umbral se aleja del valor declarado en Fuentes-Beingolea 2025. Hay que citarlo en la tesis explicando el reajuste.
- Para datasets posteriores con ROI ya recortada (Eyes-Defy-Anemia, dataset peruano si se obtiene), conviene reusar el umbral original 10%.

### Neutras

- A futuro, cuando se aplique segmentacion U-Net (Kasiviswanathan 2020) para extraer ROI conjuntival pura, los umbrales originales pueden volver a aplicar.

## Alternativas consideradas

- **Eliminar el filtro de subexposicion**: rechazada. Aun con el sesgo del parpado, descartar imagenes con >90% pixeles negros sigue siendo razonable como guardia contra captura fallida.
- **Aplicar segmentacion U-Net antes del QC**: viable pero introduce dependencia de segmentacion antes de medir calidad. Fuera del alcance de OE1.
- **Recortar las imagenes a una ROI heuristica centrada antes del QC**: introduciria asunciones no validadas. Mejor evaluar la imagen completa.

## Referencias

- Fuentes-Beingolea, J. H. et al. (2025). *Illumination-Robust Conjunctival Image Preprocessing*. International Journal of Online and Biomedical Engineering 21(7).
- Appiahene, P., Asare, J. W., Donkoh, E. T. (2023). *CP-AnemiC: A conjunctival pallor dataset*. Medicine in Novel Technology and Devices 18:100244.
- `data/processed/quality_report.csv` (genera evidencia empirica del ajuste).
- ADR 0008 (matriz SLR separada): contextualiza la diferencia entre dataset CP-AnemiC y los de adultos como el de Fuentes-Beingolea.
