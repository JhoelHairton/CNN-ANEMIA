# GPU Setup (NVIDIA + Docker + WSL2)

> Configuración para habilitar tu **NVIDIA RTX 4060 8GB** dentro del contenedor `anemia-ml`.

## Diagnóstico rápido

Ejecuta en orden:

```powershell
# 1. Driver NVIDIA activo en Windows
nvidia-smi
# Debe mostrar RTX 4060 con CUDA Version: 12.x

# 2. Docker puede ver la GPU
docker run --rm --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi
# Si falla con "WSL environment detected but no adapters were found",
# seguir la sección "Configuración" abajo
```

## Configuración (cuando falla el paso 2)

### Paso 1: Verificar driver NVIDIA Game Ready / Studio

Tu RTX 4060 necesita el driver NVIDIA versión **535.xx o superior** para soportar WSL2 GPU passthrough.

- Descargar desde: <https://www.nvidia.com/Download/index.aspx>
- Tipo: **Studio Driver** (recomendado) o **Game Ready Driver**
- Reiniciar tras instalación

### Paso 2: Docker Desktop — habilitar WSL2 backend

1. Abrir **Docker Desktop** → **Settings (Engranaje)**
2. **General** → asegurar `Use the WSL 2 based engine` está marcado
3. **Resources** → **WSL Integration**:
   - Habilitar `Enable integration with my default WSL distro`
   - Habilitar también las distros específicas (Ubuntu, etc.)
4. **Apply & Restart**

### Paso 3: Verificar NVIDIA Container Toolkit en WSL2

Si tienes Ubuntu en WSL2:

```bash
# Abrir Ubuntu (wsl --distribution Ubuntu)
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)

curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | \
  sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg

curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
```

Luego reiniciar Docker Desktop **completamente** (quit y re-abrir).

### Paso 4: Verificación final

```powershell
docker run --rm --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi
```

Debe imprimir tabla con tu RTX 4060.

```powershell
# Verificar TF detecta la GPU
docker run --rm --gpus all anemia-ml:0.1.0 python scripts/smoke_test_gpu.py
```

Debe imprimir:

```text
TensorFlow version: 2.15.0
GPUs detectadas: 1
  - PhysicalDevice(name='/physical_device:GPU:0', device_type='GPU')
OK: GPU funcionando correctamente.
```

## Fallback: trabajar sin GPU

Mientras se configura el GPU passthrough, el proyecto **funciona en CPU**.

```powershell
docker run --rm -v "%CD%/src":/workspace/src -v "%CD%/tests":/workspace/tests anemia-ml:0.1.0 pytest tests/ -v
```

**Implicaciones de trabajar en CPU**:

- Entrenamiento de MobileNetV3-small con 710 imágenes: ~2-4 horas en CPU vs ~10-15 minutos en RTX 4060.
- Inferencia y XAI: viables pero más lentos.
- **No bloquea OE1** (preprocesamiento es liviano).
- **Sí impacta OE2** (entrenar 9 configuraciones en CPU = 18-36 horas).

## Recursos

- NVIDIA WSL Quick Start: <https://docs.nvidia.com/cuda/wsl-user-guide/index.html>
- Docker Desktop WSL2 backend: <https://docs.docker.com/desktop/wsl/>
- NVIDIA Container Toolkit: <https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html>

## Si nada funciona

Alternativa: **Google Colab Pro** (ya considerado en ADR 0001). El Dockerfile no se ejecuta directamente en Colab, pero se puede portar el código del contenedor `ml` a un notebook Colab con GPU T4 o L4.

Otra alternativa: trabajar siempre con `docker run` directo sin `--gpus` mientras se resuelve WSL2.
