"""Visualizacion de mapas de saliencia para OE4: overlays y paneles comparativos.

Genera figuras PNG (matplotlib Agg, sin display) con la imagen original y los
overlays de HiResCAM / Grad-CAM, anotando la probabilidad predicha y la etiqueta
real. Utiliza un colormap JET sobre el heatmap normalizado [0,1].
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

import cv2  # type: ignore
import matplotlib

matplotlib.use("Agg")  # backend sin display (contenedor)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def colorize(heatmap: np.ndarray, colormap: int = cv2.COLORMAP_JET) -> np.ndarray:
    """Heatmap [0,1] -> imagen RGB uint8 con colormap."""
    hm = np.uint8(255 * np.clip(heatmap, 0.0, 1.0))
    color_bgr = cv2.applyColorMap(hm, colormap)
    return cv2.cvtColor(color_bgr, cv2.COLOR_BGR2RGB)


def overlay_heatmap(image_rgb: np.ndarray, heatmap: np.ndarray, alpha: float = 0.4) -> np.ndarray:
    """Mezcla el heatmap coloreado sobre la imagen (RGB uint8)."""
    img = image_rgb.astype(np.float32)
    if img.shape[:2] != heatmap.shape[:2]:
        heatmap = cv2.resize(heatmap, (img.shape[1], img.shape[0]))
    color = colorize(heatmap).astype(np.float32)
    out = alpha * color + (1.0 - alpha) * img
    return np.clip(out, 0, 255).astype(np.uint8)


def save_panel(
    out_path: Path | str,
    image_rgb: np.ndarray,
    heatmaps: Dict[str, np.ndarray],
    prob: float,
    label: Optional[int] = None,
    sample_id: str = "",
) -> Path:
    """Guarda un panel: [original | overlay por cada metodo].

    Args:
        out_path: ruta PNG de salida.
        image_rgb: (H, W, 3) uint8 RGB.
        heatmaps: {"HiResCAM": hm, "Grad-CAM": hm} con hm en [0,1].
        prob: probabilidad predicha de anemia.
        label: etiqueta real (0/1) si se conoce.
        sample_id: id de la muestra (para el titulo).
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = image_rgb.astype(np.uint8)

    n = 1 + len(heatmaps)
    fig, axes = plt.subplots(1, n, figsize=(4 * n, 4.2))
    if n == 1:
        axes = [axes]

    pred_cls = int(prob >= 0.5)
    title0 = f"{sample_id}\npred={prob:.3f} (cls {pred_cls})"
    if label is not None:
        ok = "OK" if pred_cls == int(label) else "ERR"
        title0 += f" | real={int(label)} [{ok}]"
    axes[0].imshow(img)
    axes[0].set_title(title0, fontsize=9)
    axes[0].axis("off")

    for ax, (name, hm) in zip(axes[1:], heatmaps.items()):
        ax.imshow(overlay_heatmap(img, hm))
        ax.set_title(name, fontsize=10)
        ax.axis("off")

    fig.tight_layout()
    fig.savefig(out_path, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return out_path
