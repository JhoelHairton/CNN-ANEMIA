# Frontend dashboard (OE7) — build de producción servido por nginx.
# Multi-stage: Node compila el SPA (Vite) -> nginx sirve los estáticos y proxya /api al backend.
# Para DESARROLLO con hot-reload, usar `npm run dev` nativo (ver README); este contenedor es
# para demo/despliegue de "un solo comando" (docker compose up).

# ---- Stage 1: build ----
# Para reproducibilidad mas estricta, anclar la base por digest, p.ej.:
#   FROM node:20-alpine@sha256:<digest> AS build
# (obtener con `docker buildx imagetools inspect node:20-alpine`).
FROM node:20-alpine AS build
WORKDIR /app
# package-lock.json versionado + `npm ci` => arbol de dependencias reproducible
# (npm ci exige el lockfile y respeta versiones exactas, a diferencia de npm install).
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# El build (stage efímero, se descarta) corre como root para evitar EACCES al escribir dist/:
# los archivos copiados pertenecen a root. La seguridad non-root aplica al RUNTIME (stage nginx,
# cuyo worker ya cae al usuario 'nginx'), no a este stage de compilación.
RUN npm run build

# ---- Stage 2: serve ----
# nginx:1.27-alpine ejecuta el master como root para poder enlazar el puerto 80
# (estandar). El proceso worker ya cae al usuario 'nginx' sin privilegios.
# Para un master no-root habria que migrar a nginxinc/nginx-unprivileged y exponer
# el puerto 8080 internamente, lo que obliga a ajustar el mapeo de docker-compose;
# se deja documentado para una tanda posterior y no se cambia aqui para no romper
# el arranque de un solo comando (8080:80).
# Para reproducibilidad mas estricta, anclar la base por digest, p.ej.:
#   FROM nginx:1.27-alpine@sha256:<digest>
FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -qO- http://localhost/ >/dev/null 2>&1 || exit 1
