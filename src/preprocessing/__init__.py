"""OE1: Pipeline de preprocesamiento del dataset CP-AnemiC.

Etapas:
    1. Cargar metadatos (dataset.py)
    2. Control de calidad (quality_control.py): Fuentes-Beingolea 2025
    3. Conversion espacios de color (color_spaces.py): RGB / HSV / L*a*b*
    4. Augmentacion segura (augmentation.py): NO cromatica — disponible pero NO usada en los
       runs principales (ADR 0016); trabajo futuro
    5. Particion estratificada (partition.py): anemia + age_bin + gender (seed=42)
    6. Pipeline orquestador (pipeline.py)

Dataset: CP-AnemiC v1 (Appiahene et al. 2023, CC BY 4.0).
"""
from src.preprocessing.dataset import (
    DatasetMetadata,
    age_bin,
    load_metadata,
)

__all__ = ["DatasetMetadata", "age_bin", "load_metadata"]
