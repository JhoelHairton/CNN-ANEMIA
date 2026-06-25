# ADR 0020: Restringir CORS por entorno en el backend

- Fecha: 2026-06-02
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE7

## Contexto

La auditoría (hallazgo medio, componente Backend) detectó que el backend FastAPI configura CORS
totalmente abierto (`allow_origins=['*']` con métodos y cabeceras `'*'`) en
`dashboard/backend/app/main.py`. El backend expone, tras autenticación por rol, datos sensibles de
menores (DNI/nombre, geolocalización) vía `/api/geo` y `/api/provenance/{id}`. Un CORS comodín
permite que **cualquier origen** invoque la API desde un navegador, ampliando innecesariamente la
superficie de exposición. En despliegue dockerizado (ADR 0015), nginx ya proxya `/api` desde el mismo
origen, por lo que el comodín no es necesario en runtime.

## Decisión

1. Leer los orígenes permitidos de una variable de entorno (p.ej. `CORS_ORIGINS`, lista separada por
   comas) y restringir `allow_origins` a esos dominios; **no** usar `'*'` por defecto en producción.
2. Limitar `allow_methods` a los verbos realmente usados (`GET`, `POST`, `PATCH`, `OPTIONS`) y
   `allow_headers` a los necesarios (`Authorization`, `Content-Type`).
3. En desarrollo se permite el origen del dev server de Vite (`http://localhost:5173`); en la demo
   dockerizada el mismo origen vía nginx hace innecesario CORS.

> **Estado de implementación.** Este ADR fija la decisión; el cambio en
> `dashboard/backend/app/main.py` y la variable `CORS_ORIGINS` en `.env.example` corresponden al
> componente Backend/DevOps. `\TODO(OE7-CORS)`: parametrizar orígenes y endurecer métodos/cabeceras.

## Consecuencias

### Positivas

- Reduce la superficie de exposición de una API con PII de menores (Ley 29733).
- Coherente con el despliegue por nginx (mismo origen) y con la plataforma de auth (ADR 0018).

### Negativas

- Requiere mantener la lista de orígenes por entorno (un valor más en `.env`).

### Neutras

- En desarrollo nativo, el proxy de Vite ya evita CORS; el cambio solo afecta despliegues con origen
  distinto al del backend.

## Alternativas consideradas

- **Mantener `allow_origins=['*']`**: rechazado — innecesario con proxy de mismo origen y amplía la
  exposición de datos sensibles.
- **Hardcodear los orígenes en el código**: rechazado — menos flexible que una variable de entorno y
  obliga a reconstruir la imagen por cada despliegue.

## Referencias

- Hallazgo de auditoría (2026-06-02): CORS totalmente abierto en backend con PII de menores.
- ADR 0015 (frontend dockerizado, proxy nginx), ADR 0018 (auth JWT + roles).
- `dashboard/backend/app/main.py` (configuración de `CORSMiddleware`).
