# Metodología del estudio — anemia-cnn-provenance

Este documento describe de forma completa y reproducible la metodología empleada en el proyecto *anemia-cnn-provenance* para la clasificación de anemia infantil por imagen conjuntival, la explicación de predicciones mediante XAI y la trazabilidad criptográfica (provenance). Está pensado para ser usado en presentaciones, informes y como referencia para reproducir los experimentos.

## 1. Objetivo

- Clasificar presencia/ausencia de anemia en imágenes conjuntivales pediátricas usando redes neuronales convolucionales (CNN) ligeras.
- Proveer explicaciones locales de las predicciones (XAI) mediante HiResCAM e Integrated Gradients.
- Asegurar trazabilidad criptográfica de las predicciones mediante ECDSA P-256 y export de FHIR Provenance R4.

## 2. Dataset y particionado

- Dataset: CP‑AnemiC v1 (Appiahene et al., 2023). Descargar y colocar los archivos en `data/raw/`.
- Verificación de integridad: comparar hashes con `data/raw/CHECKSUMS.txt`.
- Particionado: estratificado (por etiqueta), reproducible mediante `seed=42`. El archivo de partición se mantiene inmutable para las comparaciones y se referencia en `config.yaml`.

Referencia: CP‑AnemiC DOI: 10.17632/m53vz6b7fx.1

## 3. Preprocesamiento

- Control de calidad (QC): umbrales específicos adaptados a CP‑AnemiC (ver ADR 0011).
- Redimensionado: imágenes escaladas a `image_size` definido en `config.yaml`.
- Espacios de color: experimentos en `rgb`, `hsv` y `lab` (convertidos en `src/preprocessing/color_spaces.py`).
- No se aplica data augmentation en los runs principales (ADR 0016) para mantener comparabilidad.

## 4. Arquitecturas y configuración de entrenamiento

- Modelos comparados:
  - `baseline_cnn`: CNN entrenada desde cero (baseline).
  - `mobilenet_v3_small`: arquitectura ligera orientada a despliegue móvil.
  - `efficientnet_v2b0`: arquitectura con transfer learning para rendimiento.
- Hiperparámetros por defecto (configurable en `config.yaml`):
  - Optimizer: Adam
  - Learning rate: por defecto 1e-4
  - Loss: `binary_crossentropy`
  - Métricas: Accuracy, AUC, Precision, Recall
  - Batch size: configurable
  - Early stopping: monitor `val_auc`, paciencia 10, modo `max`, restaurar mejor modelo
  - Seed: 42 (reproducibilidad)

Implementación: el loop de entrenamiento y callbacks está en `src/training/trainer.py` y el orquestador en `src/training/run.py`.

## 5. Manejo de desbalance

- Estrategia: reponderación por clases `balanced` calculada únicamente sobre el conjunto de `y_train` (evita fuga de información). Implementado en `compute_class_weights()` en `src/training/trainer.py`.
- Justificación: evita el colapso a la clase mayoritaria en modelos de baja capacidad (ver notas en `trainer.py`).

## 6. Post‑training: cuantización y benchmarking

- Cuantización: post‑training quantization (PTQ) a los niveles FP32, FP16 e INT8. Las funciones `to_fp32`, `to_fp16`, `to_int8` se encuentran en `src/training/quantization.py`.
- Calibración INT8: se usa `representative_dataset()` con `n_samples` definido en `config.yaml`.
- Benchmark: ejecutar inferencia TFLite sobre test set para medir latencia, throughput y AUC; configuración de warmup e iteraciones en `config.yaml`. Implementación en `src/training/benchmark.py`.

## 7. Fusión de metadatos clínicos

- Estrategia: fusión tardía (late fusion) de metadatos clínicos (edad normalizada como Z‑score, género one‑hot) con la salida de la CNN.
- Estudios de ablación: configuraciones A0–A3 para cuantificar el aporte de los metadatos al desempeño. Código en `src/fusion`.

## 8. Explicabilidad (XAI) y fidelidad

- Métodos: HiResCAM (Draelos & Carin, 2020) y Integrated Gradients (Sundararajan et al., 2017), implementados en TensorFlow nativo (ADR 0014) en `src/xai`.
- Métricas de fidelidad: curvas de deletion/insertion y cálculo de AUC para cuantificar cuánto las saliencias afectan el desempeño.

Referencias XAI:
- Draelos & Carin, "HiResCAM" (2020)
- Sundararajan, Taly & Yan, "Axiomatic Attribution for Deep Networks" (Integrated Gradients, 2017)

## 9. Provenance criptográfico

- Firma: ECDSA P‑256 usada para firmar predicciones/recordatorios desde el dispositivo; en Android se integra con Android Keystore.
- Export: los metadatos de prueba y firma se exportan siguiendo FHIR Provenance R4 para integración clínica y auditoría.
- Implementación en `src/provenance`.

## 10. Evaluación estadística

- Métrica principal: AUC con IC cuando aplica.
- Pruebas: McNemar para pares de clasificador (binario), Cochran Q para comparaciones múltiples; corrección de Holm para múltiples comparaciones.
- Herramientas estadísticas: `statsmodels`, `scipy`, `pingouin` (ver `requirements.txt`).

## 11. Reproducibilidad y verificación

- Semilla central: `seed=42` en `config.yaml`. Se asegura fijar semillas en TensorFlow, NumPy y otras librerías mediante `src.utils.fix_seeds()`.
- Artefactos: los archivos de modelos finales se guardan en `models/` y los reportes en `results/reports/`.
- Verificación de artefactos: comparar SHA‑256 de los pesos regenerados con `models/CHECKSUMS.sha256`.

Comando de verificación:
```bash
sha256sum -c models/CHECKSUMS.sha256
```

## 12. Workflow reproducible (resumen de comandos)

1. Preparación:
```bash
git clone https://github.com/UPeU/anemia-cnn-provenance.git
cd anemia-cnn-provenance
cp .env.example .env
git lfs pull
```
2. Levantar contenedor ML:
```bash
docker compose up -d ml
```
3. Smoke-run de entrenamiento (1 epoch):
```bash
docker compose exec ml python -m src.training.run --arch mobilenet_v3_small --color-space rgb --epochs 1
```
4. Ejecutar XAI / Fusion / Provenance / Evaluation:
```bash
docker compose exec ml python -m src.fusion.run     --color-space rgb
docker compose exec ml python -m src.xai.run        --color-space rgb
docker compose exec ml python -m src.provenance.run --n-records 5
docker compose exec ml python -m src.evaluation.run
```

## 13. Checklist antes de presentar resultados

- Seed fijado y aplicado en todo el flujo.
- Partición y datasets inmutables entre comparaciones.
- `class_weight` calculado solo sobre `y_train`.
- Mejor checkpoint guardado por `val_auc`.
- Calibración INT8 con `representative_dataset`.
- Resultados y reportes guardados en `results/reports/`.
- Verificación de hashes de modelos si se publica reproducibilidad completa.

## 14. Recomendación para la exposición

- Mostrar diagrama del flujo: Dataset → Preprocessing → Entrenamiento → Cuantización → Benchmark → XAI → Provenance → Evaluación.
- Incluir una tabla comparativa con AUC y latencia por quant level y arquitectura.
- Presentar ejemplos visuales HiResCAM/IG junto con las curvas deletion/insertion.
- Documentar decisiones (ADRs) y limitar afirmaciones clínicas (disclaimer en README).

---

Para cualquier cita formal o sección de métodos en un artículo, puedo generar un bloque listo para pegar con referencias bibliográficas completas (BibTeX) y citas en texto. ¿Deseas que lo haga ahora? 
