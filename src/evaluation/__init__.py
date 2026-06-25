"""OE8: Evaluacion del sistema en multiples dimensiones + estadistica formal.

Tests estadisticos (stats.py): Cochran Q + Holm-Bonferroni; McNemar pareado; power a priori.
Consolidacion (consolidate.py): H1 (espacio de color) con Cochran Q + McNemar/Holm; H2
(cuantizacion); H3 (fusion, de OE3); y reporte multidimensional (discriminacion, eficiencia,
explicabilidad, integridad; usabilidad SUS queda pendiente por requerir sujetos humanos).
"""
from src.evaluation.consolidate import (
    build_report,
    evaluate_h1_colorspace,
    h2_findings,
    load_json,
    render_markdown,
    summarize_h2,
)
from src.evaluation.stats import (
    cochran_q_test,
    holm_correction,
    mcnemar_mde,
    mcnemar_pairwise,
)

__all__ = [
    "cochran_q_test",
    "holm_correction",
    "mcnemar_mde",
    "mcnemar_pairwise",
    "build_report",
    "evaluate_h1_colorspace",
    "h2_findings",
    "load_json",
    "render_markdown",
    "summarize_h2",
]
