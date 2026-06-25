# Architecture Decision Records (ADRs)

Esta carpeta contiene los registros formales de decisiones arquitectónicas del proyecto, siguiendo el formato propuesto por Michael Nygard.

Cada ADR documenta:
- El contexto de la decisión
- La decisión tomada
- Las consecuencias (positivas, negativas, neutras)
- Las alternativas consideradas y por qué fueron descartadas
- Referencias bibliográficas o técnicas

## ADRs base de Ruta B (mes 1, OE0)

| ID | Título | OE | Estado |
|---|---|---|---|
| 0001 | Adoptar Docker para el lado Python | OE0 | aceptado |
| 0002 | No dockerizar Android Studio | OE0, OE5, OE6 | aceptado |
| 0003 | Renombrar blockchain a provenance criptográfico | OE6 | aceptado |
| 0004 | ECDSA P-256 con Android Keystore en lugar de HMAC | OE6 | aceptado |
| 0005 | HiResCAM en lugar de Grad-CAM clásico | OE4 | aceptado |
| 0006 | Captum Integrated Gradients en lugar de SHAP DeepExplainer | OE4 | aceptado |
| 0007 | Eliminar INT4 del estudio principal | OE2 | aceptado |
| 0008 | Separar la matriz del SLR en primarios + referencias externas | SLR | aceptado |
| 0009 | PDFBox 3.x en lugar de iText 5/7/8 | OE5, OE6 | aceptado |
| 0010 | Migrar a net.zetetic:sqlcipher-android | OE5 | aceptado |

## ADRs surgidos durante la implementación (validados ejecutando)

| ID | Título | OE | Estado |
|---|---|---|---|
| 0011 | Umbrales de QC ajustados a CP-AnemiC (subexposición 90%) | OE1 | aceptado |
| 0012 | Fine-tuning con BatchNorm congeladas + preprocesamiento interno | OE2 | aceptado |
| 0013 | EfficientNetV2B0 en lugar de EfficientNet-Lite0 | OE2 | aceptado |
| 0014 | HiResCAM/IG nativos en TensorFlow (no pytorch-grad-cam/Captum) | OE4 | aceptado |
| 0015 | Dockerizar el frontend (build + nginx), dev nativo | OE7 | aceptado |
| 0016 | No aplicar data augmentation en los runs principales | OE2, OE3 | aceptado |
| 0017 | Enrollment trust-on-first-use; auth de API como trabajo futuro | OE6, OE7 | reemplazado por 0018 |
| 0018 | Plataforma de usuarios: autenticación JWT + roles | OE7, OE5 | aceptado |

## ADRs surgidos en la auditoría (2026-06)

| ID | Título | OE | Estado |
|---|---|---|---|
| 0019 | Implementar validación cruzada estratificada 5-fold (en lugar de retirar la afirmación) | OE8 | aceptado |
| 0020 | Restringir CORS por entorno en el backend | OE7 | aceptado |
| 0021 | Cifrar la PII de menores en reposo en el backend (simetría con SQLCipher) | OE7 | aceptado |
| 0022 | Consentimiento explícito y reducción de precisión del GPS | OE5, OE7 | aceptado |

## Plantilla para nuevos ADRs

Ver `_template.md`.

## Convenciones

- Numeración secuencial de 4 dígitos: `0001`, `0002`, ...
- Fecha en formato ISO 8601: `YYYY-MM-DD`
- Estado: `propuesto` | `aceptado` | `reemplazado por ADR-XXXX` | `obsoleto`
- Un ADR por decisión; no agrupar decisiones independientes
- ADRs son inmutables tras ser aceptados; si la decisión cambia, crear un nuevo ADR que reemplaza al anterior

## Referencias

- Michael Nygard. (2011). Documenting Architecture Decisions. https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
- ADR GitHub Organization: https://adr.github.io/
