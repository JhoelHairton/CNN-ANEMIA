"""Prueba de concepto: mapa de calor CAM on-device (sin gradientes) para la app.

Cabeza del modelo = ultimo_conv -> GAP -> Dropout -> Dense(1). Para esa estructura el CAM es exacto:
    cam(x,y) = sum_k  w_k * A_k(x,y)
donde A_k son los mapas del ultimo conv (entrada del GAP) y w_k los pesos del Dense(1).
Demuestra que se puede 'hornear' como 2a salida del TFLite y superponer en la app.
"""
import numpy as np
import tensorflow as tf
from PIL import Image

MODEL = "/workspace/models/mobilenet_v3_small_rgb_best.h5"
IMAGES = [
    "/workspace/data/raw/cp-anemic/images/Image_001.png",
    "/workspace/data/raw/cp-anemic/images/Image_002.png",
    "/workspace/data/raw/cp-anemic/images/Image_003.png",
]
SIZE = 224

m = tf.keras.models.load_model(MODEL, compile=False)
gap = m.get_layer("gap")
cam_model = tf.keras.Model(m.input, [gap.input, m.output])
w = m.get_layer("anemia_prob").get_weights()[0][:, 0]  # (C,)
print(f"gap_input(feature maps)={gap.input.shape}  W(Dense kernel)={w.shape}")

try:
    import matplotlib.cm as cm
    jet = cm.get_cmap("jet")
except Exception:
    jet = None

for path in IMAGES:
    pil = Image.open(path).convert("RGB").resize((SIZE, SIZE))
    arr = np.asarray(pil).astype("float32")  # [0,255] crudo (preprocesamiento interno, ADR 0012)
    fmaps, prob = cam_model.predict(arr[None], verbose=0)
    fmaps, prob = fmaps[0], float(prob[0, 0])

    cam = np.maximum(fmaps @ w, 0.0)          # (h,w) ReLU
    cam = cam / (cam.max() + 1e-8)
    cam_up = np.asarray(
        Image.fromarray((cam * 255).astype("uint8")).resize((SIZE, SIZE), Image.BILINEAR)
    ).astype("float32") / 255.0

    base = arr / 255.0
    if jet is not None:
        color = jet(cam_up)[..., :3]
    else:
        color = np.stack([cam_up, np.zeros_like(cam_up), 1 - cam_up], -1)
    alpha = (0.55 * cam_up)[..., None]
    overlay = np.clip(base * (1 - alpha) + color * alpha, 0, 1)

    name = path.split("/")[-1].replace(".png", "")
    Image.fromarray((overlay * 255).astype("uint8")).save(f"/workspace/results/cam_{name}.png")
    # franja: original | heatmap | overlay (para comparar)
    strip = np.concatenate([base, color, overlay], axis=1)
    Image.fromarray((strip * 255).astype("uint8")).save(f"/workspace/results/cam_strip_{name}.png")
    print(f"{name}: prob_anemia={prob:.4f}  fmaps={fmaps.shape}  cam=[{cam.min():.3f},{cam.max():.3f}]")

print("OK - overlays guardados en results/cam_*.png")
