# ADR 0001: Adoptar Docker para el lado Python del proyecto

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE0

## Contexto

El Protocolo de Reproducibilidad declarado en el PPI sec 11 promete que un revisor académico externo pueda replicar los experimentos del proyecto. La especificación inicial declaraba seed=42 + requirements.txt + partition.json versionados en Git. En la práctica, esta especificación es insuficiente:

1. El stack TensorFlow 2.15 + NumPy 1.26 + scikit-learn 1.4 + tensorflow-hub + pytorch-grad-cam + captum + quantus es frágil entre máquinas con sistemas operativos distintos.
2. CUDA y cuDNN en Windows requieren drivers específicos y proceso de instalación manual propenso a errores.
3. Persona B no necesita instalar TF localmente para hacer su trabajo (Android nativo), pero debería poder probar la inferencia Python contra una golden test sin un proceso de setup doloroso.
4. Revisores académicos de venues como MICCAI, JMIR y IEEE Access esperan artefactos reproducibles con Artifact Available / Functional badges (ACM 2020).

## Decisión

Adoptar Docker para encapsular el lado Python del proyecto (OE1-OE4, OE7, OE8) en una imagen oficial identificada por digest SHA-256. El orchestrator será docker-compose con tres servicios: `ml` (TensorFlow 2.15.0-gpu), `backend` (FastAPI), `db` (PostgreSQL 15-alpine).

## Consecuencias

### Positivas
- Reproducibilidad bit-exact verificable por digest SHA-256 de la imagen.
- Setup en máquina nueva pasa de 2-4 horas a 15-30 minutos.
- Cero conflictos de versiones entre máquinas heterogéneas de los investigadores.
- Compatibilidad directa con Google Colab Pro vía `docker run`.
- Defensa académica fuerte ante el jurado: protocolo materializado.

### Negativas
- Curva de aprendizaje Docker para Persona A: 6-8 horas en mes 1.
- Requiere Docker Desktop instalado en máquinas de desarrollo.
- GPU passthrough en Windows requiere WSL2 + NVIDIA Container Toolkit (setup adicional).
- Overhead operacional menor (~5%) en rebuild ocasional.

### Neutras
- Persona B no necesita Docker estrictamente; queda libre de aprenderlo.
- Persona A se vuelve la dueña operativa del entorno reproducible.

## Alternativas consideradas

- **Mantener venv + requirements.txt**: rechazado por insuficiencia documentada en el contexto.
- **Conda environment.yml**: viable pero menos portátil entre sistemas operativos; no resuelve CUDA en Windows tan limpiamente.
- **Singularity/Apptainer**: estándar en HPC académico, pero curva de aprendizaje mayor y soporte Windows débil.
- **Nix flakes**: máxima reproducibilidad pero curva extremadamente alta para tesis de pregrado.

## Referencias

- Boettiger, C. (2015). An introduction to Docker for reproducible research. ACM SIGOPS Operating Systems Review.
- Stodden, V., Seiler, J., & Ma, Z. (2018). An empirical analysis of journal policy effectiveness for computational reproducibility. PNAS.
- ACM. (2020). Artifact Review and Badging Version 1.1.
- Docker Docs: https://docs.docker.com/get-started/
