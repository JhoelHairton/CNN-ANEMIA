# OE8 — Validacion cruzada estratificada

Arquitectura: mobilenet_v3_small | Espacio color: rgb | K=5 (shuffle, random_state=42).

Conjunto de desarrollo (train+val): n=576. Test holdout intacto: n=102 (touched=False).

Estratificacion: ['anemia', 'age_bin', 'gender'] | Umbral: fixed_0.5.

## Metricas (media +/- DE entre folds)

| Metrica | Media | DE | Min | Max |
|---|---|---|---|---|
| accuracy | 0.8265 | 0.0403 | 0.7845 | 0.8696 |
| auc | 0.8914 | 0.0177 | 0.8649 | 0.9118 |
| f1 | 0.8569 | 0.0344 | 0.8201 | 0.8966 |
| precision | 0.8499 | 0.0325 | 0.8143 | 0.8971 |
| recall | 0.8645 | 0.0418 | 0.8261 | 0.9286 |

## Por fold

| Fold | AUC | Acc | F1 | Prec | Rec | thr |
|---|---|---|---|---|---|---|
| 1 | 0.8649 | 0.7845 | 0.8201 | 0.8143 | 0.8261 | 0.5 |
| 2 | 0.9118 | 0.8696 | 0.8905 | 0.8971 | 0.8841 | 0.5 |
| 3 | 0.8951 | 0.8696 | 0.8966 | 0.8667 | 0.9286 | 0.5 |
| 4 | 0.8851 | 0.8 | 0.8369 | 0.831 | 0.8429 | 0.5 |
| 5 | 0.9001 | 0.8087 | 0.8406 | 0.8406 | 0.8406 | 0.5 |

> Metricas REALES de la corrida de validacion cruzada (cada fold se entrena de verdad antes de evaluar); reportadas como media +/- DE sobre los folds. El test holdout (partition.json['test']) se mantiene reservado y NO se uso en la CV. Generado por 'python -m src.evaluation.run --cv'.
