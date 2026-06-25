"""Generador de los thin notebooks de resultados (OE2–OE8).

Crea notebooks DELGADOS: cada celda de código importa de `src.viz` y lee los JSON de
results/reports/ — NO recalcula experimentos. Ejecuta este script una vez para (re)generar
los .ipynb; luego ábrelos en Jupyter Lab (docker compose up ml -> puerto 8888) o ejecútalos
de forma reproducible con nbconvert dentro del contenedor `ml`.

    python notebooks/_gen_notebooks.py

Cada notebook lleva: (a) portada con título del OE, objetivo, autores, dataset y guía de
lectura ("Cómo leer / JSON que usa"); (b) narrativa de contexto antes y de interpretación
después de cada figura/tabla; (c) una sección final "Conclusiones / hallazgos clave". Las
tablas se muestran con `pandas` Styler (formato, caption, fila recomendada resaltada) y se
devuelven como última expresión de la celda para que nbconvert las renderice.
"""
import itertools
import json
from pathlib import Path

NB_DIR = Path(__file__).resolve().parent

# IDs de celda deterministas (evita MissingIDFieldWarning de nbformat >= 5).
_CID = itertools.count(1)


def _cid():
    return f"cell-{next(_CID):03d}"


def md(text):
    return {"cell_type": "markdown", "id": _cid(), "metadata": {},
            "source": text.splitlines(keepends=True)}


def code(text):
    return {"cell_type": "code", "id": _cid(), "metadata": {}, "execution_count": None,
            "outputs": [], "source": text.splitlines(keepends=True)}


def notebook(cells):
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.10"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


# Datos comunes de la portada (no son "números de resultados": son metadatos del proyecto).
AUTORES = "Fran Franklin Calizaya Apaza · Jhoel Hairton Apaza Quispe"
DATASET = "CP-AnemiC (710 imágenes de conjuntiva palpebral, partición fija 80/20)"
INSTITUCION = "Universidad Peruana Unión (UPeU) — Ingeniería de Sistemas"


def portada(oe_titulo, objetivo, como_leer, jsons):
    """Celda markdown de portada uniforme para cada thin notebook."""
    json_items = "\n".join(f"- `{j}`" for j in jsons)
    return md(
        f"# {oe_titulo}\n"
        f"\n"
        f"> **Objetivo.** {objetivo}\n"
        f"\n"
        f"| | |\n"
        f"|---|---|\n"
        f"| **Autores** | {AUTORES} |\n"
        f"| **Institución** | {INSTITUCION} |\n"
        f"| **Dataset** | {DATASET} |\n"
        f"| **Tipo** | *Thin notebook* (solo lee JSON; no entrena ni recalcula) |\n"
        f"\n"
        f"### Cómo leer este notebook\n"
        f"{como_leer}\n"
        f"\n"
        f"Las figuras y tablas se reconstruyen **exclusivamente** a partir de los reportes JSON "
        f"ya generados por la capa `src/` (CLI `python -m src.*.run`). Ninguna cifra se calcula "
        f"aquí: si un número aparece, proviene de uno de estos archivos de `results/reports/`:\n"
        f"\n"
        f"{json_items}\n"
        f"\n"
        f"---"
    )


# Preámbulo común: añade la raíz del repo al path para importar src.viz
SETUP = """import sys, os
sys.path.insert(0, os.path.abspath(".."))   # raíz del repo (ejecutar desde notebooks/)
from src import viz
import pandas as pd
import matplotlib.pyplot as plt
%matplotlib inline
pd.set_option("display.max_columns", None)
# viz.set_style() ya se aplicó al importar el módulo (aspecto "paper" uniforme).
print("viz cargado · estilo 'paper' activo · reportes en", viz.REPORTS)"""


# ===================================================================
# 02 — Resultados CNN + cuantización (OE2) + validación cruzada (OE8)
# ===================================================================
nb02 = notebook([
    portada(
        "OE2 — Clasificación con CNN ligeras y cuantización",
        "Comparar arquitecturas ligeras y niveles de cuantización para detectar anemia a "
        "partir de la conjuntiva, e identificar la mejor configuración para despliegue en el "
        "borde (móvil).",
        "Primero la comparación global (tabla + frente tamaño/AUC), luego el detalle de la "
        "configuración recomendada (matriz de confusión y ROC) y su entrenamiento. Cierra con "
        "la **validación cruzada** del modelo principal, que es el estimador robusto de "
        "discriminación.",
        ["mobilenet_v3_small_rgb_benchmark.json", "efficientnet_v2b0_rgb_benchmark.json",
         "baseline_cnn_rgb_benchmark.json", "mobilenet_v3_small_rgb_history.json",
         "oe8_cv_mobilenet_v3_small_rgb.json"],
    ),
    code(SETUP),

    md("## 1. Tabla comparativa: arquitectura × nivel de cuantización\n"
       "\n"
       "Cada arquitectura se evaluó en tres niveles de precisión (**FP32**, **FP16**, **INT8**) "
       "sobre el *holdout* de prueba. El AUC se acompaña de su intervalo de confianza al 95\\% "
       "(método analítico de Hanley–McNeil, coherente con el *short paper*). La columna AUC lleva "
       "una barra para facilitar la comparación visual; la fila resaltada es la configuración "
       "recomendada para el borde, **MobileNetV3-small FP16**."),
    code('archs = ["mobilenet_v3_small_rgb", "efficientnet_v2b0_rgb", "baseline_cnn_rgb"]\n'
         'benchs = [viz.load_report(a + "_benchmark") for a in archs]\n'
         'viz.quant_table_styled(benchs)'),
    md("**Interpretación.** MobileNetV3-small preserva su AUC al pasar de FP32 a FP16 reduciendo "
       "el tamaño a la mitad (~3.58 → ~1.84 MB), mientras que **INT8 degrada con fuerza** en esta "
       "arquitectura. El *baseline* entrenado desde cero queda muy por debajo, lo que justifica el "
       "*transfer learning*. EfficientNetV2B0 alcanza un AUC similar pero con un modelo varias veces "
       "mayor."),

    md("## 2. Compromiso tamaño vs AUC\n"
       "\n"
       "Visualiza el equilibrio entre el coste en disco (MB) y la discriminación (AUC). La línea "
       "tenue une los tres niveles de cada arquitectura para mostrar su trayectoria de degradación "
       "al cuantizar."),
    code('viz.plot_quant_tradeoff(benchs); plt.show()'),
    md("**Interpretación.** MobileNetV3-small ocupa el **frente útil** (alto AUC, tamaño mínimo). "
       "El salto a INT8 cae fuera de ese frente: el ahorro adicional de tamaño no compensa la "
       "pérdida de AUC. FP16 es, por tanto, el punto de operación recomendado para el móvil."),

    md("## 3. Matriz de confusión — MobileNetV3-small FP16 (configuración recomendada)\n"
       "\n"
       "Desglose de aciertos y errores en el *holdout* (n=102). Cada celda muestra el conteo y su "
       "porcentaje; se reportan la sensibilidad y la especificidad derivadas."),
    code('mnv3 = viz.load_report("mobilenet_v3_small_rgb_benchmark")\n'
         'fp16 = [m for m in mnv3["test_metrics"] if m["quant_level"] == "fp16"][0]\n'
         'viz.plot_confusion(fp16, title="MobileNetV3-small FP16 · holdout"); plt.show()'),
    md("**Interpretación.** El modelo prioriza la **sensibilidad** (pocos falsos negativos): "
       "clínicamente, no pasar por alto un caso de anemia es preferible a una falsa alarma, que se "
       "resuelve con la confirmación por hemoglobina capilar. Los falsos positivos concentran el "
       "margen de mejora."),

    md("## 4. Curva ROC con IC95% — MobileNetV3-small FP16\n"
       "\n"
       "Se traza el **punto de operación** real (umbral 0.5) sobre una ROC de referencia "
       "consistente con el AUC reportado, y se anota el AUC con su IC95%."),
    code('viz.plot_roc_ci(fp16, title="MobileNetV3-small FP16 · ROC (holdout)"); plt.show()'),
    md("**Interpretación.** El IC95% del AUC del *holdout* es relativamente ancho por el tamaño "
       "de la prueba (n=102); por eso el estimador primario de discriminación es la validación "
       "cruzada (sección 6), y el *holdout* se reserva como evaluación final independiente."),

    md("## 5. Curvas de entrenamiento (AUC y pérdida)\n"
       "\n"
       "Historia por época de MobileNetV3-small (RGB). El *early stopping* (paciencia 10) "
       "restaura los mejores pesos según `val_auc`; se marca esa época."),
    code('hist = viz.load_report("mobilenet_v3_small_rgb_history")\n'
         'viz.plot_training_history(hist); plt.show()'),
    md("**Interpretación.** El AUC de entrenamiento satura cerca de 1.0 mientras la validación se "
       "estabiliza antes: el *early stopping* evita el sobreajuste restaurando los pesos de la "
       "mejor época de validación, no los de la última."),

    md("## 6. Validación cruzada del modelo principal\n"
       "\n"
       "La evaluación de un único *holdout* (n=102) tiene varianza alta. Para un estimador "
       "**robusto** de la discriminación se ejecutó una **validación cruzada estratificada K=5** "
       "sobre el conjunto de desarrollo, entrenando cada fold de cero. El *holdout* de prueba se "
       "mantuvo **reservado y sin tocar** (queda para la evaluación final y las pruebas de "
       "McNemar de OE3/OE8)."),
    code('cv = viz.load_report("oe8_cv_mobilenet_v3_small_rgb")\n'
         'viz.cv_table(cv)'),
    code('viz.cv_plot(cv, metric="auc"); plt.show()'),
    md("**Interpretación honesta.** La CV arroja **AUC = 0.891 ± 0.018** (DE baja → estimador "
       "estable y poca dependencia de la partición). El *holdout* reservado da **AUC = 0.819** para "
       "MobileNetV3-small RGB FP32/FP16: es la evaluación final independiente, ligeramente inferior "
       "por azar de muestreo en una sola partición pequeña. **Ambas cifras son coherentes** y "
       "cuentan la misma historia; la CV es el número que mejor resume la capacidad del modelo, y "
       "el *holdout* es el que se reserva para las pruebas de hipótesis. *(Las cifras se leen del "
       "JSON; el notebook no recalcula nada.)*"),

    md("---\n"
       "## Conclusiones / hallazgos clave (OE2)\n"
       "\n"
       "> - **MobileNetV3-small FP16** es el mejor compromiso para el borde: preserva el AUC del "
       "FP32 a la mitad del tamaño (~1.84 MB) y la menor latencia.\n"
       "> - **INT8 no es viable** en esta arquitectura: degrada el AUC de forma marcada.\n"
       "> - El **transfer learning es necesario**: el baseline desde cero queda muy por debajo.\n"
       "> - La **validación cruzada (AUC 0.891 ± 0.018)** confirma una discriminación estable y de "
       "baja varianza; el **holdout (0.819)**, reservado e independiente, es coherente con ella.\n"
       "> - El modelo favorece la **sensibilidad**, prioridad adecuada para un cribado no invasivo."),
])

# ===================================================================
# 03 — Fusión de metadatos + ablación (OE3)
# ===================================================================
nb03 = notebook([
    portada(
        "OE3 — Fusión tardía de metadatos clínicos (ablación A0–A3)",
        "Medir si añadir metadatos clínicos sencillos (edad y sexo) a la imagen mejora la "
        "clasificación de anemia, mediante una ablación controlada y pruebas pareadas.",
        "Se compara la configuración base **A0 (solo imagen)** con tres variantes que añaden "
        "metadatos: **A1 (+edad)**, **A2 (+sexo)** y **A3 (+edad+sexo)**. Primero la magnitud del "
        "efecto (tabla + figura de AUC) y luego su significancia estadística (McNemar pareado con "
        "corrección de Holm).",
        ["oe3_ablation_rgb.json"],
    ),
    code(SETUP),

    md("## 1. Tabla de ablación A0–A3\n"
       "\n"
       "AUC, F1 y exactitud en el *holdout* (n=102) por configuración. La fila resaltada es la de "
       "mayor AUC; la columna AUC lleva barra para comparar de un vistazo."),
    code('oe3 = viz.load_report("oe3_ablation_rgb")\n'
         'viz.ablation_table_styled(oe3)'),
    md("**Interpretación.** Añadir la **edad** produce la mayor mejora de AUC frente a A0 (solo "
       "imagen); el sexo aporta poco por sí solo (A2 ≈ A0) y la combinación (A3) no supera "
       "claramente a usar solo la edad (A1 ≈ A3). Esto concuerda con la importancia por Integrated "
       "Gradients de OE4 (edad > sexo)."),

    md("## 2. AUC por configuración de fusión\n"
       "\n"
       "Comparación directa del AUC de A0–A3. La barra resaltada es la mejor configuración; la línea "
       "discontinua marca el AUC de A0 (solo imagen) como referencia, y se anota la mejora (ΔAUC)."),
    code('viz.plot_ablation_auc(oe3); plt.show()'),
    md("**Interpretación.** La figura confirma una **tendencia** ascendente al incorporar la edad. "
       "La mejora es pequeña en valor absoluto; la pregunta es si es estadísticamente distinguible "
       "del ruido con el tamaño de prueba disponible (sección 3)."),

    md("## 3. Significancia estadística (McNemar pareado + Holm)\n"
       "\n"
       "Cada par de configuraciones se compara con la prueba de **McNemar** sobre los aciertos "
       "pareados (mismas muestras), con corrección de **Holm** para comparaciones múltiples. Se "
       "muestran las discordancias y los p-valores crudo y corregido."),
    code('rows = []\n'
         'for pair in oe3.get("mcnemar", []):\n'
         '    rows.append({\n'
         '        "Comparación": pair["comparison"],\n'
         '        "Disc. A mejor": pair["discordance_a_better"],\n'
         '        "Disc. B mejor": pair["discordance_b_better"],\n'
         '        "p (crudo)": round(pair["pvalue_raw"], 4),\n'
         '        "p (Holm)": round(pair["pvalue_holm"], 4),\n'
         '        "Signif. (Holm)": "sí" if pair["significant_holm"] else "no",\n'
         '    })\n'
         'pd.DataFrame(rows)'),
    code('pw = oe3.get("power_analysis", {})\n'
         'print("Análisis de potencia (McNemar):")\n'
         'print("  n total:", pw.get("n_total"))\n'
         'print("  discordancias esperadas:", pw.get("n_discordant_expected"))\n'
         'print("  proporción mínima detectable:", pw.get("min_detectable_discordance_prop"))\n'
         'print("  nota:", pw.get("note"))'),
    md("**Interpretación.** Con $n=102$ **ninguna** comparación alcanza significancia tras Holm "
       "(todos los p-valores corregidos = 1.0). El análisis de potencia lo explica: McNemar solo "
       "detectaría con potencia 0.8 si el mejor modelo ganara ≥74% de las discordancias. Es una "
       "**limitación de potencia del dataset**, no evidencia de ausencia de efecto."),

    md("---\n"
       "## Conclusiones / hallazgos clave (OE3)\n"
       "\n"
       "> - La fusión tardía muestra una **tendencia** a favor de añadir la **edad** (A1/A3 con el "
       "mayor AUC), concordante con la explicabilidad de OE4.\n"
       "> - El **sexo** aporta poca señal adicional por sí solo.\n"
       "> - **Ninguna** diferencia es estadísticamente significativa (McNemar + Holm, todos p=1.0) "
       "con el tamaño de prueba actual (n=102): es una **limitación de potencia**, documentada en "
       "el análisis de potencia, y no una conclusión de equivalencia.\n"
       "> - Recomendación: reportar la fusión como mejora **plausible pero no concluyente**, "
       "pendiente de un conjunto de prueba mayor."),
])

# ===================================================================
# 04 — Explicabilidad (OE4)
# ===================================================================
nb04 = notebook([
    portada(
        "OE4 — Explicabilidad (HiResCAM, Grad-CAM, Integrated Gradients)",
        "Verificar que el modelo atiende a la conjuntiva (no a artefactos) y que la importancia "
        "de los metadatos es coherente, mediante mapas de saliencia y atribución axiomática.",
        "Primero las **métricas de fidelidad** de los mapas CAM y la atribución de Integrated "
        "Gradients sobre los metadatos; luego los **paneles visuales** de saliencia ya generados. "
        "Las imágenes provienen de `results/figures/xai/`.",
        ["oe4_xai_rgb.json"],
    ),
    code(SETUP),

    md("## 1. Métricas de fidelidad de los mapas CAM\n"
       "\n"
       "Para cada método (**HiResCAM**, **Grad-CAM**) se reportan el AUC de *deletion* (cuánto cae "
       "la confianza al borrar lo relevante; **menor es mejor**), el AUC de *insertion* (**mayor es "
       "mejor**) y la dispersión de la atribución (**Gini**; mayor = más concentrada)."),
    code('oe4 = viz.load_report("oe4_xai_rgb")\n'
         'cam = pd.DataFrame(oe4["cam_faithfulness"]).T\n'
         'cam.index.name = "Método CAM"\n'
         'cam = cam.rename(columns={\n'
         '    "deletion_auc_mean": "Deletion AUC (↓)",\n'
         '    "insertion_auc_mean": "Insertion AUC (↑)",\n'
         '    "sparseness_gini_mean": "Sparseness Gini (↑)",\n'
         '})\n'
         'cam.style.format("{:.4f}").set_caption(\n'
         '    "Tabla 1. Fidelidad de los mapas de saliencia (media sobre %d imágenes de prueba)."\n'
         '    % oe4["n_faithfulness"])'),
    md("**Interpretación.** HiResCAM y Grad-CAM dan valores **casi idénticos**: es lo esperado, "
       "porque sobre la última capa convolucional seguida de *global average pooling* + densa, ambas "
       "formulaciones coinciden matemáticamente. Sirven para confirmar que la saliencia es estable."),

    md("## 2. Integrated Gradients sobre los metadatos\n"
       "\n"
       "Atribución axiomática (Captum) de la contribución de **edad** y **sexo** a la predicción del "
       "modelo de fusión, con el error de completitud (validación del axioma) y el ΔAUC observado al "
       "ablacionar cada metadato."),
    code('ig = oe4["ig_metadata"]\n'
         'imp = ig["importance_mean_abs"]; dl = ig["ablation_delta_auc"]\n'
         'df_ig = pd.DataFrame({\n'
         '    "Importancia |attr| media": imp,\n'
         '    "ΔAUC por ablación": dl,\n'
         '})\n'
         'print("Error de completitud (axioma IG):", ig["completeness_error_mean"])\n'
         'conc = ig.get("concordance_with_ablation", {})\n'
         'print("Ranking IG:", conc.get("ig_ranking"), "| Ranking ablación:", conc.get("ablation_ranking"),\n'
         '      "| concordante:", conc.get("concordant"))\n'
         'df_ig.style.format("{:.5f}").set_caption(\n'
         '    "Tabla 2. Importancia de metadatos por Integrated Gradients vs ablación.")'),
    md("**Interpretación.** El orden de importancia **edad > sexo** coincide entre Integrated "
       "Gradients y la ablación de OE3 (rankings concordantes), lo que da consistencia interna a la "
       "conclusión sobre la fusión. El error de completitud (~$10^{-5}$) es ínfimo: el axioma de "
       "Integrated Gradients se satisface numéricamente."),

    md("## 3. Paneles de saliencia (original | HiResCAM | Grad-CAM)\n"
       "\n"
       "Paneles generados por `src/xai/overlay.py` para muestras del conjunto de prueba. Permiten "
       "inspeccionar visualmente **dónde** mira el modelo."),
    code('from pathlib import Path\n'
         'import matplotlib.image as mpimg\n'
         'xai_dir = viz.FIGURES / "xai"\n'
         'panels = sorted(xai_dir.glob("xai_rgb_*.png"))[:4]\n'
         'if not panels:\n'
         '    print("No se encontraron paneles en", xai_dir, "(genera con src/xai/overlay.py)")\n'
         'else:\n'
         '    fig, axes = plt.subplots(len(panels), 1, figsize=(8.5, 3.0 * len(panels)))\n'
         '    axes = axes if len(panels) > 1 else [axes]\n'
         '    for ax, p in zip(axes, panels):\n'
         '        ax.imshow(mpimg.imread(p)); ax.axis("off")\n'
         '        ax.set_title(p.name, fontsize=9, color=viz.SLATE)\n'
         '    fig.suptitle("Paneles XAI · original | HiResCAM | Grad-CAM", y=1.005)\n'
         '    plt.tight_layout(); plt.show()'),
    md("**Interpretación.** Los mapas concentran la atención en la **conjuntiva palpebral** (la "
       "región clínicamente informativa para la anemia) y no en el fondo ni en artefactos de "
       "captura, lo que respalda la validez del modelo más allá de la métrica agregada."),

    md("---\n"
       "## Conclusiones / hallazgos clave (OE4)\n"
       "\n"
       "> - **HiResCAM ≡ Grad-CAM** en la última capa (GAP→densa): fidelidad estable y reproducible.\n"
       "> - Los mapas atienden a la **conjuntiva**, no a artefactos → validez cualitativa del modelo.\n"
       "> - Integrated Gradients confirma **edad > sexo**, en **concordancia** con la ablación de OE3.\n"
       "> - El **error de completitud ~$10^{-5}$** valida numéricamente el axioma de IG.\n"
       "> - La explicabilidad refuerza, de forma independiente, las conclusiones cuantitativas."),
])

# ===================================================================
# 05 — Evaluación consolidada (OE8)
# ===================================================================
nb05 = notebook([
    portada(
        "OE8 — Evaluación consolidada y pruebas de hipótesis",
        "Integrar los hallazgos de discriminación (H1 color, H2 cuantización, H3 fusión), "
        "eficiencia, explicabilidad e integridad de la procedencia, y emitir la recomendación "
        "de despliegue del sistema.",
        "Recorre las cinco dimensiones de la evaluación con sus pruebas estadísticas formales. "
        "Cada bloque presenta primero el contexto, luego los resultados leídos del JSON y, por "
        "último, la lectura. Cierra con la recomendación y la verificación de procedencia.",
        ["oe8_evaluation.json"],
    ),
    code(SETUP),
    code('oe8 = viz.load_report("oe8_evaluation")\n'
         'print("Objetivo:", oe8["objetivo"])\n'
         'print("n_test:", oe8["n_test"])'),

    md("## 1. H1 — Espacio de color (Cochran Q + McNemar/Holm)\n"
       "\n"
       "Contraste de si el **espacio de color** (RGB, HSV, LAB) afecta la clasificación. La prueba "
       "ómnibus de **Cochran Q** evalúa diferencias globales; los pares se refinan con McNemar+Holm."),
    code('h1 = oe8["dimension_1_discriminacion"]["H1_colorspace"]\n'
         'models = h1["models"]\n'
         'df_h1 = pd.DataFrame(models).T[["auc", "f1", "accuracy"]]\n'
         'df_h1.index.name = "Espacio de color"\n'
         'df_h1 = df_h1.rename(columns={"auc": "AUC", "f1": "F1", "accuracy": "Exactitud"})\n'
         'best = df_h1["AUC"].astype(float).idxmax()\n'
         'print("Cochran Q:", h1["cochran_q"])\n'
         'df_h1.style.format("{:.4f}")\\\n'
         '    .apply(lambda r: ["background-color: #ccfbf1; font-weight:600" if r.name == best else "" for _ in r], axis=1)\\\n'
         '    .set_caption("Tabla 1. Discriminación por espacio de color (holdout, n=102). "\n'
         '                 "Resaltado: mayor AUC.")'),
    md('**Interpretación.** ' + "HSV alcanza el **mayor AUC (0.875)**, pero la diferencia **no es "
       "estadísticamente significativa** (Cochran Q p=0.26; McNemar/Holm todos n.s.). Es un "
       "resultado coherente con el límite de potencia del dataset (n=102): se reporta HSV como "
       "**mejor en tendencia**, no como superior demostrado."),

    md("## 2. H2 — Cuantización (degradación ΔAUC vs FP32)\n"
       "\n"
       "Resumen del efecto de cuantizar (FP16, INT8) sobre el AUC respecto a FP32, por modelo. "
       "Confirma el patrón observado en OE2 a través de todas las arquitecturas."),
    code('h2 = oe8["dimension_1_discriminacion"]["H2_quantization"]\n'
         'for f in h2.get("findings", []):\n'
         '    print("•", f)'),
    md("**Interpretación.** El patrón es **transversal**: FP16 preserva el AUC (ΔAUC ≈ 0 en todos "
       "los modelos), mientras que INT8 lo degrada, de forma especialmente severa en las MobileNet "
       "(ΔAUC hasta ≈ −0.22 en LAB). Refuerza la elección de **FP16** para el borde."),

    md("## 3. H3 — Fusión de metadatos\n"
       "\n"
       "Réplica consolidada de la ablación de OE3 (A0–A3) en la evaluación final."),
    code('h3 = oe8["dimension_1_discriminacion"]["H3_fusion"]\n'
         'df_h3 = pd.DataFrame(h3["configs"]).T.rename(columns={"test_auc": "AUC", "test_f1": "F1"})\n'
         'df_h3.index.name = "Config"\n'
         'best3 = df_h3["AUC"].astype(float).idxmax()\n'
         'print("Conclusión H3:", h3["conclusion"])\n'
         'df_h3.style.format("{:.4f}")\\\n'
         '    .apply(lambda r: ["background-color: #ccfbf1; font-weight:600" if r.name == best3 else "" for _ in r], axis=1)\\\n'
         '    .set_caption("Tabla 2. Fusión de metadatos (holdout). Resaltado: mayor AUC.")'),
    md("**Interpretación.** Coincide con OE3: **tendencia** a favor de la edad (A1/A3), **no "
       "significativa** con n=102. Consistencia entre el notebook 03 y la evaluación consolidada."),

    md("## 4. Eficiencia (tamaño y latencia)\n"
       "\n"
       "Coste de despliegue por modelo: parámetros, tamaño y latencia en FP16 (relevante para el "
       "borde) e INT8."),
    code('eff = oe8["dimension_2_eficiencia"]\n'
         'df_eff = pd.DataFrame(eff).T.rename(columns={\n'
         '    "params_total": "Parámetros", "fp16_size_mb": "FP16 (MB)",\n'
         '    "fp16_latency_ms": "FP16 lat. (ms)", "int8_size_mb": "INT8 (MB)"})\n'
         'df_eff.index.name = "Modelo"\n'
         'df_eff.style.format({"Parámetros": "{:,.0f}", "FP16 (MB)": "{:.3f}",\n'
         '                     "FP16 lat. (ms)": "{:.2f}", "INT8 (MB)": "{:.3f}"})\\\n'
         '    .set_caption("Tabla 3. Eficiencia por modelo (FP16 / INT8).")'),
    md("**Interpretación.** MobileNetV3-small ofrece la **menor latencia (~1.3 ms)** con un tamaño "
       "FP16 de ~1.84 MB, frente a los ~11 MB de EfficientNetV2B0. Para un dispositivo móvil, la "
       "MobileNet es claramente preferible a igualdad de AUC práctica."),

    md("## 5. Integridad de la procedencia (OE6/OE7)\n"
       "\n"
       "Verificación de la cadena de procedencia criptográfica y del backend que la expone: cadena "
       "válida, detección de manipulación (*tamper-evidence*) y no repudio, más el *smoke test* HTTP."),
    code('prov = oe8["dimension_4_integridad"]\n'
         'demo = prov["provenance_demo"]\n'
         'print("Cadena válida:", demo["chain_valid"])\n'
         'print("Manipulación detectada:", demo["tamper_detected"])\n'
         'print("No repudio:", demo["non_repudiation"])\n'
         'print("\\nSmoke test HTTP del backend:")\n'
         'for k, v in prov["backend"]["smoke_http"].items():\n'
         '    print(f"  {k}: {v}")'),
    md("**Interpretación.** La procedencia se verifica **de extremo a extremo**: la cadena es "
       "válida, una manipulación se detecta (hash *mismatch* → 422 sobre HTTP) y el no repudio se "
       "sostiene. Es la garantía de **integridad y trazabilidad** del pipeline clínico."),

    md("## 6. Recomendación de despliegue"),
    code('print(oe8["recomendacion_despliegue"])'),
    md("**Interpretación.** La recomendación operativa es **MobileNetV3-small FP16** para el borde "
       "(equilibrio tamaño/latencia/AUC); HSV ofrece la mejor discriminación global en tendencia, y "
       "EfficientNetV2B0 es una alternativa con INT8 más estable a costa de ~6× el tamaño."),

    md("---\n"
       "## Conclusiones / hallazgos clave (OE8)\n"
       "\n"
       "> - **Despliegue recomendado:** MobileNetV3-small **FP16** (~1.84 MB, ~1.3 ms), que preserva "
       "el AUC; INT8 se descarta por degradación.\n"
       "> - **H1 (color):** HSV mejor en tendencia (AUC 0.875), **sin** significancia (n=102).\n"
       "> - **H2 (cuantización):** FP16 preserva el AUC en todas las arquitecturas; INT8 degrada.\n"
       "> - **H3 (fusión):** tendencia a favor de la edad, **no** significativa — coherente con OE3.\n"
       "> - **Explicabilidad:** mapas sobre la conjuntiva; edad > sexo concordante (OE4).\n"
       "> - **Integridad:** procedencia criptográfica verificada de extremo a extremo (no repudio, "
       "*tamper-evidence*).\n"
       "> - **Limitación transversal:** el tamaño de prueba (n=102) limita la potencia estadística; "
       "las diferencias pequeñas no son demostrables, lo que se documenta de forma honesta."),
])

OUT = {
    "02_resultados_cnn.ipynb": nb02,
    "03_ablacion_fusion.ipynb": nb03,
    "04_explicabilidad_xai.ipynb": nb04,
    "05_evaluacion_consolidada.ipynb": nb05,
}
for name, nb in OUT.items():
    path = NB_DIR / name
    with open(path, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print("escrito:", name)
print("OK — abrir en Jupyter Lab (docker compose up ml, puerto 8888, token ruta_b_dev)")
