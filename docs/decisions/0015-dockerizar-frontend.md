# ADR 0015: Dockerizar el frontend (build de producción + nginx), manteniendo dev nativo

- Fecha: 2026-05-31
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE7

## Contexto

El backend (FastAPI) y la base de datos (PostgreSQL) ya viven en `docker-compose` (ADR 0001).
El dashboard web (React + Vite, OE7-frontend) se desarrolló con Node nativo (`npm run dev`).
Surgió la pregunta de si dockerizar también el frontend, considerando que el desarrollo Android
explícitamente NO se dockeriza (ADR 0002).

La diferencia clave con Android: el frontend es **web puro** (Node + un puerto), sin dependencia
de USB, emuladores ni IDE; por tanto se dockeriza de forma limpia, al contrario que Android.

## Decisión

Dockerizar el frontend con un **Dockerfile multi-stage**:

1. Etapa `build` (`node:20-alpine`): `npm install` + `vite build` → genera `dist/`.
2. Etapa `serve` (`nginx:alpine`): sirve `dist/` como SPA y **proxya `/api` (y `/healthz`,
   `/readyz`, `/version`) al servicio `backend:8000`** por la red interna de Docker.

Se añade el servicio `frontend` a `docker-compose` (puerto 8080), de modo que
`docker compose up` levanta **db + backend + frontend** con un solo comando.

Para **desarrollo activo** se mantiene `npm run dev` nativo (hot-module-reload rápido); el
contenedor es para **demo/defensa/despliegue**. El proxy de desarrollo (vite.config.js) y el
proxy de nginx cumplen el mismo rol en cada modo.

## Consecuencias

### Positivas
- Stack web completo en **un comando** (`docker compose up`), ideal para la defensa.
- **Reproducible**: versiones fijas; no depende de la versión de Node del evaluador.
- **Sin CORS en runtime**: nginx proxya `/api` internamente (mismo origen para el navegador).
- El build en Docker **permite validar el frontend en el entorno del lado servidor** (un fallo
  de `vite build` aborta la imagen), sin requerir Node nativo.
- Production-like: un despliegue real sirve estáticos tras nginx; el contenedor lo modela.

### Negativas
- El hot-reload (HMR) dentro de Docker con bind mounts en Windows es frágil/lento; por eso el
  desarrollo se hace nativo y el contenedor sirve el build.
- Complejidad menor adicional (Dockerfile + nginx.conf + servicio en compose).

### Neutras
- CORS queda habilitado en el backend de todos modos (para despliegues donde el frontend se
  sirva desde otro origen).

## Alternativas consideradas

- **Dev server de Vite dentro de Docker**: rechazado por HMR poco fiable en Windows y peor DX.
- **No dockerizar (solo `npm run dev`)**: rechazado; pierde el “un comando”, depende de la
  versión de Node del usuario y no modela el despliegue.
- **Servir el build con el propio backend FastAPI (StaticFiles)**: viable, pero acopla frontend
  y backend en un proceso; nginx es más estándar, desacoplado y eficiente para estáticos.

## Referencias

- ADR 0001 (Docker para el lado Python), ADR 0002 (no dockerizar Android).
- Vite — Building for Production: https://vitejs.dev/guide/build.html
- nginx como reverse proxy para SPA + API.
