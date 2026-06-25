# Auditoría del proyecto anemia-cnn-provenance

_Fecha: 2026-06-02 · Auditoría multi-agente (86 agentes, 3 fases: auditoría → verificación adversarial → síntesis) · **114 hallazgos** (111 confirmados, 3 refutados tras verificación)._

## Resumen ejecutivo

**Veredicto:** el proyecto es **maduro, ambicioso y técnicamente sólido** — integra cinco componentes (CNN ligera + cuantización, fusión de metadatos, XAI, provenance criptográfico y evaluación estadística) sobre una base de reproducibilidad real (seed 42, Docker, 18 ADRs, capa `src/` testeable). Aun así, la auditoría detectó **5 hallazgos críticos y 16 altos** que conviene resolver **antes de defender la tesis y antes de cualquier despliegue**. Ninguno invalida el trabajo; todos son corregibles y la mayoría son rápidos.

Los riesgos se concentran en tres frentes:

1. **Integridad académica (lo más urgente para la defensa).** `config.yaml` y la *metodología de la tesis* afirman **validación cruzada estratificada 5-fold (n=142/fold)** que **el código nunca ejecuta**: todos los resultados provienen de **una sola partición holdout (474/102/102, n_test=102)**. Además, las hipótesis H1/H2/H3 están **numeradas de forma contradictoria** entre secciones y la de cuantización **se enuncia al revés de lo que muestran los resultados**. Un jurado lo detectaría. *(C3, C5, A4, A5, A6)*

2. **Seguridad y privacidad de datos de menores (Ley 29733).** Autenticación con **secretos públicos por defecto** (`JWT_SECRET=change_me_in_production`, `admin/admin123`) que el `.env` real no sobreescribe → **tokens de administrador forjables**; **PII (DNI/nombre) en texto plano** en Postgres; **GPS de precisión fina capturado automáticamente sin consentimiento** y adjuntado a registros "anónimos"; y **términos clínicos prohibidos** por el propio `config.yaml` ("tamizaje", "diagnóstico") usados en toda la UI. *(C1, C2, A11, A14, A15, A16)*

3. **Reproducibilidad de la entrega.** `git lfs pull` **no reproduce los modelos** (23 de 24 sin versionar); el `Dockerfile` ignora `BASE_IMAGE` (la CI compila GPU creyendo compilar CPU); `docker compose up` **falla en un clon limpio** (env_file obligatorio); el frontend usa `npm install` sin lockfile; y la **CI no ejecuta** los tests de backend, frontend ni Android. *(C4, A2, A7, A8, A9)*

La buena noticia: **lo difícil ya está hecho** (el método, el provenance end-to-end, los ADRs, los resultados reales). Lo que falta es **endurecer, alinear el discurso con el código y completar la cobertura** — ver §4 (qué falta) y §6 (plan en 3 olas).

> ⚠️ Regla del proyecto respetada: este informe **no inventa datos**. Donde el método promete algo que el código no hace (CV 5-fold, benchmark físico, SUS), la recomendación es **implementarlo o corregir la afirmación** — nunca rellenar con cifras ficticias.

## Análisis por clusters (causas raíz)

Los 111 hallazgos se reducen a **6 causas raíz**. Atacar la causa resuelve varios hallazgos a la vez:

| Cluster | Causa raíz | Hallazgos clave | Arreglo de fondo |
|---|---|---|---|
| **1. El texto promete más que el código** | afirmaciones (tesis/config/docs) no sincronizadas con la implementación real | C3, C5, A4, A5, A6, A13 + DOI/género/SUS/README | una pasada de "verdad ↔ documento" + ADR |
| **2. Secretos por defecto** | fallbacks inseguros en la configuración de seguridad | C1, C2 + defaults de compose, login UI, Android | secretos obligatorios + *fail-fast* + rotación |
| **3. Privacidad de menores (Ley 29733)** | minimización/consentimiento no implementados de forma consistente | A11, A14, A15, A16 + cleartext, disclaimer | minimizar + consentir + cifrar + terminología |
| **4. Repro rompe en clon limpio** | la cadena clone→build→run nunca se probó desde cero | C4, A7, A8, A9 + pin por digest, root | probar el camino de cero y corregirlo |
| **5. CI/Tests incompletos** | la CI quedó centrada en `src/` Python | A2, A3 + Android/frontend sin test, sin umbral | ampliar CI + tests clave faltantes |
| **6. Profundidad de investigación** | trabajo futuro aún abierto | XAI pixel-level, HiResCAM vs Grad-CAM, benchmark físico, SUS, CV real | priorizar según calendario de tesis |

## Veredicto para la defensa

- **¿Defendible hoy?** Casi. El **bloqueante es el Cluster 1**: la tesis y `config.yaml` afirman validación cruzada 5-fold que no se ejecutó, y hay hipótesis contradictorias. Es lo primero que cuestionaría un jurado. Se corrige en **~1 día** (vía "corregir afirmaciones") o más si se implementa 5-fold real.
- **¿Desplegable con datos reales de niños?** Todavía no: requiere cerrar **Clusters 2 y 3** (acceso + privacidad). Para una demo con datos ficticios basta el Cluster 2 mínimo.
- **Ruta corta a "defendible":** Ola 1 (~1 día) + decisión de CV. **A "producto seguro":** + Ola 2 (~1 semana).

## Conteo por severidad

🔴 **Críticas: 5** · 🟠 **Altas: 16** · 🟡 Medias: 45 · 🔵 Bajas: 38 · ⚪ Info: 7

## Hallazgos priorizados (todos)

| # | Sev | Componente | Hallazgo | Esf. |
|---|-----|------------|----------|------|
| 1 | 🔴 critica | Backend | JWT_SECRET cae a un valor público por defecto: tokens admin forjables (el .env real no lo define) | S |
| 2 | 🔴 critica | Backend | Admin inicial sembrado con contraseña por defecto 'admin123' (ADMIN_PASSWORD no está en .env) | S |
| 3 | 🔴 critica | Paper/Tesis | La metodología de la tesis afirma validación cruzada 5-fold (n=142/fold) que NO se ejecutó: todos los resultados son una única partición fija n=102 | M |
| 4 | 🔴 critica | DevOps | Solo 1 de 24 modelos está versionado: `git lfs pull` del README no reproduce los modelos | M |
| 5 | 🔴 critica | ML/Metodología | config.yaml declara validacion cruzada 5-fold que NO existe en el codigo (solo holdout unico) | L |
| 6 | 🟠 alta | Backend | Sin rate limiting / lockout en /api/auth/login: fuerza bruta de credenciales sin freno | M |
| 7 | 🟠 alta | Tests/CI | CI no ejecuta los tests del backend (auth/RBAC/chain-tamper) ni instala sus dependencias | S |
| 8 | 🟠 alta | Tests/CI | No existe test de paridad de canonicalización Python↔Kotlin (firma cripto cross-platform sin verificar) | M |
| 9 | 🟠 alta | Paper/Tesis | Etiquetado de hipotesis H1/H2/H3 contradictorio DENTRO de la tesis (metodologia vs introduccion/resultados/discusion) | S |
| 10 | 🟠 alta | Paper/Tesis | El enunciado de la hipotesis de cuantizacion en la metodologia de la tesis contradice sus propios resultados (afirma que INT8 preserva) | S |
| 11 | 🟠 alta | Completitud | Validacion cruzada 5-fold declarada pero no implementada | L |
| 12 | 🟠 alta | DevOps | El Dockerfile ignora el --build-arg BASE_IMAGE: la CI compila la imagen GPU creyendo compilar la CPU | S |
| 13 | 🟠 alta | DevOps | `docker compose up` falla en clon limpio: env_file: .env es obligatorio y .env está en .gitignore | S |
| 14 | 🟠 alta | DevOps | Frontend no reproducible: `npm install` (no `npm ci`) y package-lock.json está gitignored | S |
| 15 | 🟠 alta | Docs | dashboard/frontend/README.md contradice frontalmente ADR 0015 y ADR 0018 (describe una app que ya no existe) | S |
| 16 | 🟠 alta | Frontend | PII de menores (DNI + nombre) expuesta a todo supervisor y en exportaciones, sin anonimización ni control fino | M |
| 17 | 🟠 alta | ML/Metodología | Desbalance ~60% sin manejo (class_weight/umbral) y colapso del baseline_cnn a F1=0 no explicado | M |
| 18 | 🟠 alta | ML/Metodología | Afirmacion de reproducibilidad 'bit-exact' inalcanzable: determinismo de ops GPU desactivado por defecto y nunca activado | M |
| 19 | 🟠 alta | Ética/Legal | Términos PROHIBIDOS por config.yaml ('tamizaje', 'diagnóstico') usados de forma pervasiva en la UI desplegada (web + Android) | M |
| 20 | 🟠 alta | Ética/Legal | DNI y nombre de menores almacenados en TEXTO PLANO en Postgres (protección asimétrica vs. cifrado en Android) | M |
| 21 | 🟠 alta | Ética/Legal | GPS de precisión fina capturado automáticamente sin consentimiento y adjuntado a registros 'anónimos' (riesgo de re-identificación de menores) | M |
| 22 | 🟡 media | Android | La clave de firma NO exige ni verifica respaldo en hardware (TEE/StrongBox): la garantía 'no extraíble' no está asegurada | M |
| 23 | 🟡 media | Android | usesCleartextTraffic=true global sin networkSecurityConfig: JWT y PII de menores viajan sobre HTTP | M |
| 24 | 🟡 media | Android | Credenciales por defecto (admin/admin123) hardcodeadas y mostradas en la pantalla de login | S |
| 25 | 🟡 media | Android | Dependencia de seguridad en versión alpha en ruta crítica (cifrado de PII de menores) | S |
| 26 | 🟡 media | Android | Captura por cámara genera un hash de imagen NO reproducible (rompe la garantía de provenance sobre la imagen real) | M |
| 27 | 🟡 media | Backend | CORS totalmente abierto (allow_origins=['*'] + métodos/headers '*') en backend con PII de menores | S |
| 28 | 🟡 media | Backend | Sin límites de tamaño en campos de entrada (public_key_pem, signature, record_json, name): DoS por payload | M |
| 29 | 🟡 media | Backend | Gap: tokens JWT sin revocación/invalidación ni 'jti'; cambio de contraseña/rol no invalida sesiones | M |
| 30 | 🟡 media | Tests/CI | Cero tests en la app Android pese a tener scaffolding de testing declarado | M |
| 31 | 🟡 media | Tests/CI | El endpoint PATCH /api/users/{id} (update_user) no tiene ninguna prueba | S |
| 32 | 🟡 media | Tests/CI | CI sin umbral mínimo de cobertura: pytest-cov solo reporta, no falla | S |
| 33 | 🟡 media | Tests/CI | Frontend (React/Vite) sin ningún test ni paso de build/test en CI | M |
| 34 | 🟡 media | Tests/CI | No se testea la inferencia cuantizada on-device (AnemiaClassifier.kt) ni la equivalencia de predicción Python↔Android | L |
| 35 | 🟡 media | Paper/Tesis | DOI y autoria de CP-AnemiC inconsistentes entre el paper y la tesis | S |
| 36 | 🟡 media | Paper/Tesis | Cita de la version espanola del SUS (salamanca_hervas2020) es un marcador sin datos pero se cita en la metodologia como referencia real | S |
| 37 | 🟡 media | Paper/Tesis | Inconsistencia en la codificacion del genero: 'one-hot [M,F] aporta 3 dimensiones' contradice el JSON (2 dims) | S |
| 38 | 🟡 media | Paper/Tesis | TODOs pendientes que afectan verificabilidad academica (prevalencia, URL repo, latencia fisica, etica, abstract EN, antecedentes SLR) | M |
| 39 | 🟡 media | DevOps | Imágenes base sin pinning por digest: la reproducibilidad 'bit-exact' depende de tags mutables | M |
| 40 | 🟡 media | DevOps | Contenedores corren como root: backend y frontend exponen servicios de red sin usuario no privilegiado | M |
| 41 | 🟡 media | DevOps | CI no cubre frontend (build/lint) ni Android (assemble/lint): regresiones de OE5/OE6/OE7-frontend pasan sin detección | M |
| 42 | 🟡 media | DevOps | Defaults de credenciales débiles en docker-compose (changeme / change_me_in_production) | S |
| 43 | 🟡 media | DevOps | CI/pre-commit sin escaneo de secretos ni de vulnerabilidades de dependencias | M |
| 44 | 🟡 media | Docs | CITATION.cff desactualizado: arquitectura y stack XAI contradicen ADR 0013 y ADR 0014 | S |
| 45 | 🟡 media | Docs | CITATION.cff presenta SUS n>=12 + UMUX-Lite como realizado, pero es trabajo futuro (incoherente con el propio README) | S |
| 46 | 🟡 media | Docs | README.md omite src/provenance/ de la estructura (el aporte #4 no aparece en el árbol) | S |
| 47 | 🟡 media | Docs | README.md lista solo 10 de 18 ADRs; faltan los 8 ADRs de implementación (0011-0018) | S |
| 48 | 🟡 media | Docs | Ni README ni QUICKSTART mencionan la plataforma de autenticación (login/roles, ADR 0018), una decisión grande y visible | S |
| 49 | 🟡 media | Docs | .env.example no incluye ADMIN_USERNAME/ADMIN_PASSWORD usados por el seed de admin (ADR 0018) | S |
| 50 | 🟡 media | XAI | No existe atribución pixel-level axiomática sobre la IMAGEN de conjuntiva (núcleo de la tesis) | M |
| 51 | 🟡 media | XAI | La ventaja de HiResCAM sobre Grad-CAM (justificación central de ADR 0005) no se demuestra empíricamente | M |
| 52 | 🟡 media | Frontend | XSS almacenado vía popups de Leaflet que interpolan device_id sin sanitizar | S |
| 53 | 🟡 media | Frontend | Credenciales por defecto admin/admin123 impresas en la pantalla de login | S |
| 54 | 🟡 media | Frontend | Sin error boundary global: un error de render deja la app en blanco | S |
| 55 | 🟡 media | ML/Metodología | Umbral de decision fijo en 0.5 sin seleccion de punto de operacion en validacion | M |
| 56 | 🟡 media | ML/Metodología | Umbrales de QC calibrados sobre las 710 imagenes (todo el dataset) -> leve fuga hacia test | S |
| 57 | 🟡 media | Provenance | La garantía 'clave en TEE/StrongBox' se afirma pero no se configura ni se verifica en código | M |
| 58 | 🟡 media | Provenance | No existe test que verifique bytes canónicos idénticos entre Python y Kotlin (contrato de firma cross-platform) | M |
| 59 | 🟡 media | Provenance | Non-repudiation acotada: TOFU permite enrolar dispositivos nuevos sin auth y device_id lo elige el cliente | L |
| 60 | 🟡 media | Provenance | model_id inconsistente entre Android (firmado), contrato Python y demo/tests | S |
| 61 | 🟡 media | Provenance | El recurso FHIR Provenance R4 tiene desviaciones de la especificación (signature.type, entity.role, agent.type) | M |
| 62 | 🟡 media | Provenance | Captura por cámara firma un thumbnail re-encodeado: image_sha256 no es reproducible ni corresponde a la imagen real | M |
| 63 | 🟡 media | Ética/Legal | Disclaimer médico ausente en las pantallas operativas de la web (solo enterrado en 'Acerca de') | S |
| 64 | 🟡 media | Ética/Legal | No existe plantilla de consentimiento informado/asentimiento ni constancia CEI en el repositorio | M |
| 65 | 🟡 media | Ética/Legal | Transmisión de PII/GPS de menores sobre HTTP en claro (usesCleartextTraffic) — aceptado como 'prototipo' pero sin barrera para producción | M |
| 66 | 🟡 media | Ética/Legal | Credenciales por defecto admin/admin123 expuestas en la UI de ambos clientes | S |
| 67 | 🔵 baja | Android | Release sin ofuscación/optimización R8 (isMinifyEnabled=false) y sin reglas de keep | M |
| 68 | 🔵 baja | Android | Manejo de errores de login y sync demasiado opaco: no distingue credenciales inválidas, token expirado ni fallo de red | S |
| 69 | 🔵 baja | Android | Redimensionado de imagen en cliente (createScaledBitmap bilineal) puede divergir del resize de entrenamiento, afectando reproducibilidad de la inferencia | M |
| 70 | 🔵 baja | Backend | Validación de dominio ausente: lat/lng sin rango, dni sin formato, prediction sin enum | S |
| 71 | 🔵 baja | Backend | Conteo de anemia en /api/summary es frágil: depende del espaciado exacto del JSON serializado | M |
| 72 | 🔵 baja | Backend | DDL con f-string en _migrate_geo_columns (sin Alembic) — seguro hoy, pero patrón a evitar y migración no versionada | M |
| 73 | 🔵 baja | Backend | Gap: sin pin de versión base de la imagen ni usuario no-root en el Dockerfile del backend | S |
| 74 | 🔵 baja | Tests/CI | El job docker-build no incluye smoke test de la imagen del backend ni levanta los servicios | S |
| 75 | 🔵 baja | Tests/CI | Tests de fidelidad XAI (deletion/insertion) verifican longitud pero no la dirección esperada del comportamiento | M |
| 76 | 🔵 baja | Paper/Tesis | Afirmacion de '18 ADR' en la metodologia no verificable contra artefactos del repo entregados | S |
| 77 | 🔵 baja | DevOps | El backend carece de .dockerignore: COPY . . filtra .pytest_cache (y arriesga incluir artefactos/credenciales locales) | S |
| 78 | 🔵 baja | DevOps | El badge 'reproducible bit-exact' del README sobre-promete frente al determinismo real (ops GPU desactivado) | S |
| 79 | 🔵 baja | Docs | ADR 0017 sigue con 'Estado: aceptado' aunque fue reemplazado por ADR 0018 (incoherencia de estado) | S |
| 80 | 🔵 baja | Docs | ADR 0018 no sigue el formato de _template.md (campos de cabecera distintos, sin sección 'Alternativas consideradas', viñetas con emoji) | S |
| 81 | 🔵 baja | Docs | Inconsistencia interna en README/QUICKSTART: el árbol de src/xai etiqueta 'Captum + Quantus' contra el aporte #3 (TF nativo) del mismo README | S |
| 82 | 🔵 baja | Docs | Decisiones de UI no documentadas como ADR: dark mode y arquitectura SPA multi-vista del dashboard | S |
| 83 | 🔵 baja | Docs | QUICKSTART.md desactualizado: 'frontend React (proximamente)', '10 ADRs base' y referencia a 'make verify'/tag inicial ya superados | S |
| 84 | 🔵 baja | XAI | Métricas de fidelidad débiles y con relación invertida (deletion ≥ insertion), no declaradas como débiles en el paper | S |
| 85 | 🔵 baja | XAI | build_grad_model asume topología estrictamente secuencial; rompe silenciosamente con skip-connections o cabezas multi-rama | S |
| 86 | 🔵 baja | XAI | Normalización min-max por imagen del CAM puede amplificar ruido en mapas casi planos | S |
| 87 | 🔵 baja | XAI | tape.watch(feat) colocado después del forward; redundante y potencial fuente de confusión/error futuro | S |
| 88 | 🔵 baja | XAI | n_steps=64 en IG sin verificación de convergencia; el test de completitud usa 256 pasos, no 64 | S |
| 89 | 🔵 baja | XAI | concordance_with_ablation es direccional trivial con 2 covariables; se presenta como triangulación robusta | S |
| 90 | 🔵 baja | Frontend | JWT almacenado en localStorage (exfiltrable ante cualquier XSS) | M |
| 91 | 🔵 baja | Frontend | Caída del backend: degradación silenciosa y sin acción de reintento clara | M |
| 92 | 🔵 baja | Frontend | Refetch N+1 en Evaluaciones y Epidemiología (fetchAllRecords) reintroduce el patrón que /api/summary venía a resolver | M |
| 93 | 🔵 baja | Frontend | Elementos clicables sin semántica de botón / tecla Espacio sin preventDefault | S |
| 94 | 🔵 baja | Frontend | Mapa interactivo (role=application) sin alternativa de datos accesible equivalente | S |
| 95 | 🔵 baja | Frontend | Validación de formularios apoyada solo en HTML/disabled; sin feedback de campo ni manejo de DNI | S |
| 96 | 🔵 baja | ML/Metodología | Incoherencia entre stratify_by de config (anemia,gender) y lo que el pipeline realmente estratifica (anemia,gender,age_bin) | S |
| 97 | 🔵 baja | ML/Metodología | Logica de doble-compilacion fragil en train_model (getattr default True invertido) | S |
| 98 | 🔵 baja | ML/Metodología | reseed antes de cada config de ablacion no garantiza barajado identico por reshuffle_each_iteration | M |
| 99 | 🔵 baja | ML/Metodología | Potencia estadistica limitada (n=102) reconocida en codigo pero el config la sobreestima | S |
| 100 | 🔵 baja | Provenance | Ordenamiento de claves en Kotlin usa orden de unidades UTF-16, no de code-points como Python sort_keys | S |
| 101 | 🔵 baja | Provenance | ECDSA: firma no determinista y sin normalización low-S (maleabilidad de firma) | S |
| 102 | 🔵 baja | Provenance | Esquema de la API no valida el formato de hashes/probabilidad del payload firmado | S |
| 103 | 🔵 baja | Ética/Legal | strings.xml de Android casi vacío: textos clínicos, disclaimer y consentimiento hardcodeados en Kotlin (no localizables ni auditables) | S |
| 104 | 🔵 baja | Ética/Legal | Atribución CC BY 4.0 de CP-AnemiC: completa en repo/tesis pero con autores/identificadores inconsistentes entre fuentes | S |
| 105 | ⚪ info | Android | Singleton de BD y passphrase residen en memoria durante toda la vida del proceso, sin posibilidad de zeroización | S |
| 106 | ⚪ info | Android | El comprobante compartido se envía como texto plano por Intent del sistema; riesgo bajo de fuga de contexto clínico | S |
| 107 | ⚪ info | Backend | /version expone PYTHONHASHSEED (fuga menor de información de entorno) | S |
| 108 | ⚪ info | Paper/Tesis | Coherencia narrativa paper vs codigo: lo afirmado coincide con lo implementado (sin sobreafirmacion) — verificacion positiva | S |
| 109 | ⚪ info | DevOps | Servicio ml de desarrollo (tail -f /dev/null) con restart: unless-stopped y sin healthcheck | S |
| 110 | ⚪ info | XAI | Quantus prometido en ADR 0014 como evaluación complementaria, no implementado | S |
| 111 | ⚪ info | Provenance | Inconsistencia documental: docstrings hablan de OE6/OE5 'Fase 4' mientras el contrato y el código viven en OE6/OE7 | S |

## Detalle — Críticos y Altos

### 🔴 [1] JWT_SECRET cae a un valor público por defecto: tokens admin forjables (el .env real no lo define)

- **Severidad:** critica · **Componente:** Backend · **Categoría:** seguridad · **Esfuerzo:** S · **Confianza:** alta
- **Archivo:** `dashboard/backend/app/security.py:30 ; docker-compose.yml:47 ; .env:1-26`
- **Evidencia:** security.py:30 `JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret-change-me")`. docker-compose.yml:47 resuelve `JWT_SECRET=${JWT_SECRET:-change_me_in_production}`. El archivo .env REAL de despliegue (leído) solo contiene `DB_PASSWORD=dev_only_1779991517` y NO define JWT_SECRET, ni el .env.example lo deja resuelto. Por tanto, al arrancar con docker-compose, el secreto efectivo de firma es el literal PÚBLICO `change_me_in_production`. Como create_access_token (línea 54) firma con HS256 usando ese secreto, cualquiera que conozca el valor (está en el repo) puede forjar un JWT con `{"sub":"admin","role":"admin"}` válido y obtener acceso total, incluida la PII de menores expuesta por /api/geo, /api/provenance/{id} (dni, patient_name).
- **Recomendación:** Hacer que el secreto sea OBLIGATORIO sin fallback: `JWT_SECRET = os.environ["JWT_SECRET"]` y fallar el arranque (lifespan) si no está o si es uno de los placeholders conocidos (change_me*, dev-secret*). Quitar el default `:-change_me_in_production` de docker-compose. Documentar en .env.example `openssl rand -base64 48` y verificar que el .env real tenga JWT_SECRET con >=32 bytes aleatorios. Tras rotar, todos los tokens previos quedan inválidos (deseado).

### 🔴 [2] Admin inicial sembrado con contraseña por defecto 'admin123' (ADMIN_PASSWORD no está en .env)

- **Severidad:** critica · **Componente:** Backend · **Categoría:** seguridad · **Esfuerzo:** S · **Confianza:** alta
- **Archivo:** `dashboard/backend/app/security.py:94-104 ; .env:1-26`
- **Evidencia:** seed_admin: `username = os.environ.get("ADMIN_USERNAME", "admin")` y `password = os.environ.get("ADMIN_PASSWORD", "admin123")`. El .env real NO define ADMIN_USERNAME ni ADMIN_PASSWORD, así que al primer arranque se crea admin/admin123 (credenciales triviales y públicas). Combinado con CORS abierto y sin rate limiting, es un acceso administrativo inmediato a datos sensibles de menores (Ley 29733).
- **Recomendación:** Exigir ADMIN_PASSWORD por env sin default y abortar el seed si falta (o generar una aleatoria y loguearla una sola vez para forzar cambio). Alternativamente, marcar `must_change_password=True` en el admin sembrado y bloquear endpoints hasta que se cambie. Añadir ADMIN_PASSWORD al .env.example con instrucción de generarla aleatoria.

### 🔴 [3] La metodología de la tesis afirma validación cruzada 5-fold (n=142/fold) que NO se ejecutó: todos los resultados son una única partición fija n=102

- **Severidad:** critica · **Componente:** Paper/Tesis · **Categoría:** coherencia · **Esfuerzo:** M · **Confianza:** alta
- **Archivo:** `C:/Nueva carpeta (18)/overleaf-tesis/secciones/03_metodologia.tex:302-342 vs C:/Nueva carpeta (18)/overleaf-tesis/secciones/04_resultados.tex:15 y todos los JSON`
- **Evidencia:** Metodologia OE8 (lineas 302-306): 'La evaluacion del desempeno se realiza mediante validacion cruzada estratificada de 5 particiones (5-fold)...'. Analisis estadistico (lineas 338-342): 'tamano de efecto minimo detectable MDE h>=0.45, considerando n=142 observaciones por particion (fold)'. Pero los resultados (04_resultados.tex:15) dicen 'Todas las metricas de prueba reportadas corresponden al subconjunto de test (n=102)'; oe8_evaluation.json y oe2_comparison.json reportan un unico split (train474/val102/test102), no hay 5 folds ni n=142 en ningun JSON. El paper corto (03_metodologia.tex) NO menciona 5-fold: describe particion 474/102/102. Se describe un metodo (CV 5-fold) que el codigo no ejecuto.
- **Recomendación:** Eliminar de la metodologia de la tesis toda referencia a validacion cruzada 5-fold y a 'n=142 observaciones por fold'. Sustituir por la descripcion real: particion estratificada unica train/val/test (474/102/102, seed=42) y analisis de potencia sobre n=102 (n_discordant~30,6; MDE prop=0,745) tal como esta en oe8_evaluation.json power_analysis. Si se desea CV, ejecutarla y re-generar los JSON; de lo contrario, no afirmarla.

### 🔴 [4] Solo 1 de 24 modelos está versionado: `git lfs pull` del README no reproduce los modelos

- **Severidad:** critica · **Componente:** DevOps · **Categoría:** reproducibilidad · **Esfuerzo:** M · **Confianza:** sin-verif
- **Archivo:** `README.md:29 (instrucción `git lfs pull`); models/ (24 archivos .tflite/.h5 en disco, 23 UNTRACKED); .gitignore:66-69`
- **Evidencia:** `git lfs ls-files` devuelve UN solo objeto (android-app/.../mobilenet_v3_small_rgb_fp16.tflite). En models/ hay 24 modelos en disco (baseline_cnn_*, efficientnet_v2b0_*, fusion_A0-A3, mobilenet_v3_small_{rgb,hsv,lab}_{best.h5,fp16,fp32,int8}.tflite) y `git ls-files "*.tflite" "*.h5"` devuelve solo 1; `git status --short` los lista todos como `??` (untracked). Lo único commiteado bajo models/ es models/.gitkeep. El README:24-30 promete 'Cualquier revisor académico reproduce los experimentos con: git clone … git lfs pull … docker compose up' y la estructura (README:87) dice 'models/ bind-mount con Git LFS'. Pero `git lfs pull` NO trae archivos que nunca se commitearon: un clon limpio deja models/ vacío y los notebooks/inferencia/Android que dependen de esos pesos fallan.
- **Recomendación:** Decidir y documentar una de dos estrategias y hacerla consistente: (a) versionar los modelos finales necesarios para revisión en LFS (`git add models/*.tflite models/*.h5 && git commit`) — verificar antes el presupuesto LFS de GitHub (1 GB/mes gratis; 24 modelos h5+tflite pueden excederlo), o (b) si los modelos son regenerables, NO prometer `git lfs pull` para ellos y en su lugar documentar que se regeneran con los comandos `docker compose exec ml python -m src.training.run …` ya listados, publicando además los SHA-256 esperados de cada modelo (provenance) para verificación. En cualquier caso, alinear README:29/87 con la realidad.

### 🔴 [5] config.yaml declara validacion cruzada 5-fold que NO existe en el codigo (solo holdout unico)

- **Severidad:** critica · **Componente:** ML/Metodología · **Categoría:** reproducibilidad · **Esfuerzo:** L · **Confianza:** sin-verif
- **Archivo:** `config.yaml:102-112 (evaluation.cross_validation n_splits:5, stratify_by; power_analysis expected_mde_h:0.45 "con n=142/fold"); ausencia total en src/**`
- **Evidencia:** config.yaml afirma `cross_validation: n_splits: 5` con `stratify_by: [anemia, age_bin, gender]` y `power_analysis: expected_mde_h: 0.45 # con n=142/fold detectamos h>=0.45`. Un grep exhaustivo por `StratifiedKFold|KFold|n_splits|cross_val|fold` en src/ no encuentra NINGUNA implementacion. partition.py solo hace `train_test_split` dos veces (70/15/15). data/processed/partition.json confirma un split unico: train=474, val=102, test=102. Todo el pipeline (training/run.py, fusion/ablation.py, evaluation/consolidate.py) entrena 1 vez y evalua en ese unico test de n=102. El numero '142/fold' del config ni siquiera coincide con la realidad (no hay folds; el test real es 102). Si la tesis/paper afirma CV 5-fold, es una afirmacion no respaldada por el codigo ni por los resultados (results/reports/*).
- **Recomendación:** Resolver la incoherencia de una de dos formas, documentando con ADR: (A) Implementar realmente StratifiedKFold(n_splits=5, shuffle=True, random_state=42) sobre train+val manteniendo el test holdout, y reportar metricas como media+/-DE por fold (esto es lo que el config y el power analysis prometen); o (B) si se mantiene el holdout unico por costo computacional, ELIMINAR cross_validation de config.yaml y corregir power_analysis para que refleje n=102, y asegurar que tesis/short-paper NO afirmen validacion cruzada. La opcion A es la correcta para una tesis con n pequeno (reduce varianza del estimador). No dejar el config afirmando algo que el codigo no hace.

### 🟠 [6] Sin rate limiting / lockout en /api/auth/login: fuerza bruta de credenciales sin freno

- **Severidad:** alta · **Componente:** Backend · **Categoría:** seguridad · **Esfuerzo:** M · **Confianza:** alta
- **Archivo:** `dashboard/backend/app/auth_api.py:34-40 ; dashboard/backend/app/main.py:64-69`
- **Evidencia:** login() compara la contraseña sin ningún contador de intentos ni backoff; no hay middleware de rate limiting en main.py (grep de slowapi/limiter/throttle = 0 resultados) ni dependencia en requirements.txt. Con bcrypt el coste por intento es moderado, pero nada impide miles de intentos automatizados contra admin/usuarios, especialmente con la password por defecto débil.
- **Recomendación:** Añadir rate limiting (p.ej. slowapi/limits) al endpoint de login por IP+usuario (ej. 5/min, 20/h) y opcionalmente lockout temporal tras N fallos. Registrar intentos fallidos para auditoría. Documentar como ADR.

### 🟠 [7] CI no ejecuta los tests del backend (auth/RBAC/chain-tamper) ni instala sus dependencias

- **Severidad:** alta · **Componente:** Tests/CI · **Categoría:** reproducibilidad · **Esfuerzo:** S · **Confianza:** alta
- **Archivo:** `.github/workflows/ci.yml:71 (run: pytest tests/) y :56-66 (Install dependencies)`
- **Evidencia:** El job python-tests corre `pytest tests/ -v --cov=src` (solo el dir raíz tests/), y el paso de instalación pone únicamente tensorflow-cpu, numpy, pandas, scipy, sklearn, skimage, opencv, Pillow, statsmodels, pytest, pyyaml, dotenv. NO instala fastapi, sqlalchemy, python-jose, passlib/bcrypt ni httpx. Por tanto dashboard/backend/app/tests/ (test_auth.py, test_provenance_api.py, test_health.py) jamás se colecta NI podría importarse en CI aunque se invocara. pyproject.toml:64 refuerza esto con `testpaths = ["tests"]`. Resultado: toda la lógica de seguridad probada (login, jerarquía de roles promotor<supervisor<admin, rechazo 403, tamper 422, bad_index, no-auto-borrado) corre solo localmente y puede romperse en main sin que CI lo note.
- **Recomendación:** Añadir un job `backend-tests` en ci.yml que: (1) instale -r dashboard/backend/requirements.txt (que ya incluye fastapi, sqlalchemy, jose, passlib[bcrypt], httpx, pytest); (2) instale el paquete src (las pruebas importan src.provenance); (3) ejecute `pytest dashboard/backend/app/tests/ -v` con PYTHONPATH adecuado (working-directory dashboard/backend y `pythonpath=. ../..`). Alternativamente, unificar en un solo pytest que cubra ambos árboles. Verificar que el job falle si faltan deps.

### 🟠 [8] No existe test de paridad de canonicalización Python↔Kotlin (firma cripto cross-platform sin verificar)

- **Severidad:** alta · **Componente:** Tests/CI · **Categoría:** seguridad · **Esfuerzo:** M · **Confianza:** alta
- **Archivo:** `android-app/.../provenance/Canonical.kt:22-44 vs src/provenance/canonical.py:45-47; tests/test_provenance.py (ausente)`
- **Evidencia:** El dispositivo Android firma `Provenance.blockMessage` (Canonical.bytes) y el servidor Python verifica con `block_message`/canonical_bytes; el modelo de no-repudiación EXIGE bytes idénticos. Canonical.kt reimplementa a mano sort_keys (`sortedBy { it.key as String }`), separadores y escaping (\uXXXX para <0x20), pero NO hay ningún golden-vector compartido: tests/test_provenance.py solo prueba el lado Python (canonical_json({'b':1,'a':2})=='{"a":2,"b":1}') y NO compara contra una salida Kotlin congelada. Cualquier divergencia (orden de Unicode, escape de '/', no-ASCII por ensure_ascii=False, formato de probabilidad) haría que TODA firma del móvil falle en producción o, peor, pase con bytes distintos. Riesgo no detectable por la suite actual.
- **Recomendación:** Crear un fixture de vectores dorados: un JSON con records de prueba (incluyendo no-ASCII, espacios, decimales) y sus `canonical_bytes` hex + block_hash, generado por Python y commiteado. (1) Test Python que reproduzca esos hashes (regresión). (2) Test JVM en android-app (src/test, JUnit ya declarado en build.gradle.kts:91) que cargue el MISMO JSON y asserte que Canonical.json/blockMessage produce los mismos bytes/hash. Incluir caracteres de control y '/' para fijar el contrato de escaping.

### 🟠 [9] Etiquetado de hipotesis H1/H2/H3 contradictorio DENTRO de la tesis (metodologia vs introduccion/resultados/discusion)

- **Severidad:** alta · **Componente:** Paper/Tesis · **Categoría:** coherencia · **Esfuerzo:** S · **Confianza:** alta
- **Archivo:** `C:/Nueva carpeta (18)/overleaf-tesis/secciones/03_metodologia.tex:105-122 vs 01_introduccion.tex:75-77 y 04_resultados.tex:241-243`
- **Evidencia:** En metodologia (03_metodologia.tex:105-122) H1=discriminacion (CNN transfer learning > baseline), H2=fusion de metadatos, H3=cuantizacion (FP16/INT8). En la introduccion (01_introduccion.tex:75-77) H1=espacio de color, H2=cuantizacion, H3=fusion. En resultados (04_resultados.tex:241-243) y discusion (05_discusion.tex:10-31) se usa H1=color, H2=cuantizacion, H3=fusion. Es decir, la MISMA tesis define H1/H2/H3 con dos asignaciones distintas e incompatibles; ademas la 'H1=discriminacion vs baseline' de la metodologia nunca se contrasta formalmente en OE8 (no hay prueba estadistica baseline vs CNN, solo se describe el colapso del baseline).
- **Recomendación:** Unificar las tres hipotesis en TODO el documento con una sola numeracion (recomendado el de intro/resultados/discusion: H1=espacio de color, H2=cuantizacion, H3=fusion de metadatos). Reescribir 03_metodologia.tex:105-122 para que coincida. Si se conserva una hipotesis 'transfer learning vs baseline', numerarla aparte y aportar su prueba estadistica o reformularla como hallazgo descriptivo.

### 🟠 [10] El enunciado de la hipotesis de cuantizacion en la metodologia de la tesis contradice sus propios resultados (afirma que INT8 preserva)

- **Severidad:** alta · **Componente:** Paper/Tesis · **Categoría:** coherencia · **Esfuerzo:** S · **Confianza:** alta
- **Archivo:** `C:/Nueva carpeta (18)/overleaf-tesis/secciones/03_metodologia.tex:117-122`
- **Evidencia:** Metodologia (lineas 117-122) enuncia H3(cuantizacion): 'La cuantizacion post-entrenamiento (FP16 e INT8) preserva el desempeno dentro de un margen aceptable frente a FP32...'. Esto contradice directamente los resultados/discusion (04_resultados.tex:269 y 05_discusion.tex:22) y el JSON (oe8_evaluation.json H2: mobilenet INT8 dAUC=-0.1888 RGB, -0.2215 LAB), donde INT8 degrada de forma apreciable. La hipotesis tal como esta redactada en metodologia quedaria refutada en su parte INT8.
- **Recomendación:** Reformular la hipotesis de cuantizacion en la metodologia para que sea coherente con la version de la intro/resultados: 'FP16 preserva el AUC mientras que INT8 lo degrada de forma apreciable' (que es lo que efectivamente se contrasta y se concluye como 'parcialmente sustentada' en 04_resultados.tex:269).

### 🟠 [11] Validacion cruzada 5-fold declarada pero no implementada

- **Severidad:** alta · **Componente:** Completitud · **Categoría:** reproducibilidad · **Esfuerzo:** L · **Confianza:** sin-verif
- **Archivo:** `config.yaml:102-105 vs src/evaluation/run.py`
- **Evidencia:** config declara n_splits:5 pero no hay KFold en src/; todo usa el split unico 474/102/102.
- **Recomendación:** Implementar StratifiedKFold(5) o retirar n_splits de config.

### 🟠 [12] El Dockerfile ignora el --build-arg BASE_IMAGE: la CI compila la imagen GPU creyendo compilar la CPU

- **Severidad:** alta · **Componente:** DevOps · **Categoría:** bug · **Esfuerzo:** S · **Confianza:** sin-verif
- **Archivo:** `Dockerfile:5 (FROM hardcodeado); .github/workflows/ci.yml:85-90`
- **Evidencia:** ci.yml:86 ejecuta `docker buildx build --build-arg BASE_IMAGE=tensorflow/tensorflow:2.15.0 -t anemia-ml:ci …` con el comentario 'Build ml image (sin GPU para CI)'. Pero el Dockerfile línea 5 es `FROM tensorflow/tensorflow:2.15.0-gpu` y `grep ARG Dockerfile` no devuelve nada: no existe `ARG BASE_IMAGE`. Docker emite un warning 'BASE_IMAGE was not consumed' y usa siempre la base -gpu (CUDA 12.2 + cuDNN), no la CPU. La CI por tanto descarga ~3 GB extra de capas GPU innecesarias y NO valida realmente el build CPU que pretende; el smoke-test (ci.yml:102) pasa igual porque TF detecta CPU aunque la imagen traiga el stack GPU.
- **Recomendación:** Declarar el argumento y usarlo: añadir antes del FROM `ARG BASE_IMAGE=tensorflow/tensorflow:2.15.0-gpu` y cambiar la línea a `FROM ${BASE_IMAGE}`. Así la CI compila de verdad la variante CPU y local/compose mantienen GPU por defecto. Verificar que el `RUN python -c "… list_physical_devices('GPU')"` (Dockerfile:45) no rompa la build CPU (en CPU devuelve [] sin error, OK).

### 🟠 [13] `docker compose up` falla en clon limpio: env_file: .env es obligatorio y .env está en .gitignore

- **Severidad:** alta · **Componente:** DevOps · **Categoría:** reproducibilidad · **Esfuerzo:** S · **Confianza:** sin-verif
- **Archivo:** `docker-compose.yml:51-52 (env_file: - .env); .gitignore:88-90; .env.example (existe)`
- **Evidencia:** docker-compose.yml:51-52 declara para el servicio backend `env_file:\n  - .env`. En Compose, un env_file inexistente es un ERROR fatal (`env file .env not found`), no un warning. .gitignore:89 ignora `.env` (correcto por seguridad) y `git ls-files .env` confirma que NO está versionado. Existe .env.example versionado, pero compose apunta a `.env`, no a `.env.example`. Resultado: tras `git clone`, el `docker compose up -d` que el README:30 promete como 'un solo comando' aborta hasta que el usuario cree manualmente .env. El README de despliegue no menciona el paso `cp .env.example .env`.
- **Recomendación:** Dos opciones: (a) hacer el env_file opcional con `env_file: [{ path: .env, required: false }]` (sintaxis Compose v2.24+) ya que las variables clave (DB_PASSWORD, JWT_SECRET) tienen defaults `${VAR:-…}` en el propio compose; o (b) documentar explícitamente en README el paso `cp .env.example .env` antes de `docker compose up`. Preferible (a) para el frontend Dockerfile y un arranque sin fricción del jurado.

### 🟠 [14] Frontend no reproducible: `npm install` (no `npm ci`) y package-lock.json está gitignored

- **Severidad:** alta · **Componente:** DevOps · **Categoría:** reproducibilidad · **Esfuerzo:** S · **Confianza:** sin-verif
- **Archivo:** `dashboard/frontend/Dockerfile:9-10; .gitignore:134 (package-lock.json ignorado); dashboard/frontend/package.json:12-20 (deps con ^)`
- **Evidencia:** dashboard/frontend/Dockerfile:10 ejecuta `RUN npm install`, que resuelve rangos semver y puede actualizar dependencias en cada build. package.json usa rangos abiertos (`react: ^18.2.0`, `vite: ^5.2.0`, `leaflet: ^1.9.4`, etc.). El lockfile que congelaría versiones existe en disco (`dashboard/frontend/package-lock.json`, 56 KB) pero .gitignore:134 lo excluye y `git ls-files` confirma que NO está versionado (`git check-ignore` lo marca). Sin lockfile en el repo, dos builds en fechas distintas producen árboles de dependencias diferentes — contradice el badge 'reproducible-bit-exact' del README:8 para la capa de presentación.
- **Recomendación:** Versionar el lockfile (eliminar la línea 134 de .gitignore y `git add dashboard/frontend/package-lock.json`) y cambiar el Dockerfile a `COPY package.json package-lock.json ./` + `RUN npm ci`. `npm ci` exige lockfile y reproduce el árbol exacto, además de ser más rápido en CI. El brief incluso señala que el frontend no está en CI (ver hallazgo aparte): añadir lockfile habilita un `npm ci && npm run build` reproducible en CI.

### 🟠 [15] dashboard/frontend/README.md contradice frontalmente ADR 0015 y ADR 0018 (describe una app que ya no existe)

- **Severidad:** alta · **Componente:** Docs · **Categoría:** coherencia · **Esfuerzo:** S · **Confianza:** sin-verif
- **Archivo:** `dashboard/frontend/README.md:3,7,37-58 vs docs/decisions/0015-dockerizar-frontend.md y 0018-plataforma-auth-jwt-roles.md`
- **Evidencia:** El README del frontend declara: linea 3 'Interfaz web (React + Vite) de **solo lectura**'; linea 7 '> No se dockeriza (igual que Android, ADR 0002 por analogia): se desarrolla con Node nativo'. Ambas afirmaciones son falsas hoy: ADR 0015 DECIDIÓ dockerizar el frontend (Dockerfile multi-stage + servicio 'frontend' en docker-compose, puerto 8080) y ADR 0018 implementó una plataforma de usuarios con login y roles (promotor/supervisor/admin). El propio README se autocontradice: tras decir 'No se dockeriza' en linea 7, la seccion 'Opcion Docker' (lineas 27-35) explica cómo dockerizarlo. Además 'Que muestra' (37-42) y 'Estructura' (51-58) listan solo 4 componentes (StatsBar, DeviceList, ChainView, FhirModal) cuando src/components/ contiene 15: Login.jsx, Users.jsx, Profile.jsx, Configuracion.jsx, Epidemiologia.jsx, Evaluaciones.jsx, Dispositivos.jsx, ChainView, DeviceList, FhirModal, StatsBar, StatCard, Summary, CopyButton, Icons. No menciona login/auth/roles en absoluto.
- **Recomendación:** Reescribir dashboard/frontend/README.md: (1) eliminar 'solo lectura' y la frase 'No se dockeriza (ADR 0002 por analogia)' — sustituir por referencia a ADR 0015 (dockerizado) y ADR 0018 (auth+roles); (2) documentar el flujo de login (admin/admin123 por defecto), los 3 roles y qué ve cada uno; (3) actualizar 'Estructura'/'Que muestra' al set real de 15 componentes y vistas (Epidemiologia, Evaluaciones, Usuarios, Perfil, Configuracion, dark mode).

### 🟠 [16] PII de menores (DNI + nombre) expuesta a todo supervisor y en exportaciones, sin anonimización ni control fino

- **Severidad:** alta · **Componente:** Frontend · **Categoría:** etica · **Esfuerzo:** M · **Confianza:** alta
- **Archivo:** `dashboard/frontend/src/lib/records.js:27-28 y :52-56; dashboard/frontend/src/components/Evaluaciones.jsx:127; dashboard/backend/app/provenance_api.py:184-199 (get_chain devuelve dni/patient_name con _reader)`
- **Evidencia:** get_chain (provenance_api.py:194-195) devuelve dni y patient_name a cualquier rol _reader (supervisor=2 según App.jsx:30 LEVELS). fetchAllRecords los aplana (records.js:27-28) y la tabla los muestra en claro: `{r.patientName || r.dni || <span>Anónimo</span>}` (Evaluaciones.jsx:127). recordsToCsv los incluye en el CSV descargable (records.js:52 header con 'dni','patient_name'; :56) y exportFhir arma un bundle con los recursos completos. No hay enmascarado (p.ej. mostrar solo iniciales o DNI parcial), ni rol específico para ver PII, ni registro de quién la consulta/exporta. Dado que CLAUDE.md marca 'Datos sensibles de menores: Ley 29733; DNI OPCIONAL, anónimo por defecto', exponer DNI+nombre completos a todo supervisor y permitir su descarga masiva es un riesgo de privacidad real.
- **Recomendación:** Minimización de datos en el cliente y/o backend: por defecto enmascarar (iniciales del nombre, DNI parcial tipo ****5678) y revelar el dato completo solo bajo un rol/permiso explícito y con justificación; gatear la exportación CSV/FHIR con PII tras ese permiso y registrar la acción (auditoría). Documentar la decisión como ADR. Si el objetivo de la tesis es 'anónimo por defecto', considerar no devolver dni/patient_name en /api/provenance salvo petición explícita y autorizada.

### 🟠 [17] Desbalance ~60% sin manejo (class_weight/umbral) y colapso del baseline_cnn a F1=0 no explicado

- **Severidad:** alta · **Componente:** ML/Metodología · **Categoría:** gap · **Esfuerzo:** M · **Confianza:** sin-verif
- **Archivo:** `src/training/trainer.py:148-154 (model.fit sin class_weight); src/training/run.py:126; src/fusion/ablation.py:157; results/reports/oe2_comparison.md:7-9`
- **Evidencia:** partition.json (metadata.class_distribution) muestra train={1:287, 0:187} = 60.5% anemia. `model.fit(train_ds, validation_data=val_ds, epochs=..., callbacks=...)` NO pasa `class_weight` ni `sample_weight` (grep por class_weight/compute_class_weight/sample_weight en todo src/ => 'No matches found'). Consecuencia concreta: results/reports/oe2_comparison.json muestra baseline_cnn_rgb con confusion {tn:38, fp:0, fn:64, tp:0}, accuracy 0.3725, F1 0.000 — el modelo predice TODO-NEGATIVO (clasico colapso por desbalance + capacidad insuficiente). En la tabla oe2_comparison.md aparece 'F1 0.000' SIN ninguna nota que explique que el baseline colapso a la clase mayoritaria. No hay ADR sobre desbalance (revisados docs/decisions/0001-0018).
- **Recomendación:** 1) Calcular class_weight con sklearn.utils.class_weight.compute_class_weight('balanced', ...) SOLO sobre y_train y pasarlo a model.fit(class_weight=...). 2) Documentar explicitamente en oe2_comparison.md y en la tesis que baseline_cnn colapsa (predice todo no-anemia, F1=0) — es un resultado legitimo de 'piso de comparacion', pero DEBE narrarse, no quedar como un 0.000 mudo que un revisor lea como error de medicion. 3) Crear un ADR 'manejo de desbalance' que justifique la decision (class_weight vs focal loss vs umbral). 4) Como AUC ya es la metrica de early stopping, el ranking de modelos buenos no se ve afectado, pero el baseline si.

### 🟠 [18] Afirmacion de reproducibilidad 'bit-exact' inalcanzable: determinismo de ops GPU desactivado por defecto y nunca activado

- **Severidad:** alta · **Componente:** ML/Metodología · **Categoría:** reproducibilidad · **Esfuerzo:** M · **Confianza:** sin-verif
- **Archivo:** `src/utils/seed.py:20-33,59-63 (deterministic_ops=False por defecto); src/training/run.py:75 (fix_seeds(seed) sin flag); src/training/trainer.py:126; config.yaml:5-6; src/preprocessing/partition.py:14`
- **Evidencia:** seed.py documenta y por defecto NO activa `tf.config.experimental.enable_op_determinism()` (deterministic_ops=False), por incompatibilidad real con fused batch-norm congelada (ADR 0012). El propio docstring admite: 'solo se sacrifica la bit-exactitud de las ops GPU'. TODOS los entrypoints llaman `fix_seeds(seed)` sin el flag (run.py:75, trainer.py:126, ablation.py:90/131, pipeline.py:102), por lo que el entrenamiento en GPU NO es determinista a nivel de op. Sin embargo, multiples lugares afirman 'reproducibilidad bit-exact': seed.py:1, partition.py:14 ('Con seed=42 (reproducibilidad bit-exact...)'), y el comentario de config.yaml. Ademas data_pipeline build_dataset usa shuffle con `reshuffle_each_iteration=True` (data_pipeline.py:172), correcto para entrenar pero otra fuente de no-bit-exactitud entre corridas.
- **Recomendación:** Alinear la afirmacion con la realidad: cambiar 'bit-exact' por 'reproducibilidad controlada por semilla' en seed.py, partition.py y config.yaml. La PARTICION y el preprocesamiento SI son bit-exact (CPU, seed fijo) — eso si se puede afirmar. Para el ENTRENAMIENTO, documentar en un ADR/limitaciones que el determinismo de ops GPU se sacrifica por la BN congelada (ADR 0012) y reportar metricas con tolerancia (p.ej. +/- en AUC) o promediar varias semillas. Opcionalmente, ofrecer un modo 'eval determinista en CPU' (ya contemplado en el docstring) para reproducir inferencia exacta.

### 🟠 [19] Términos PROHIBIDOS por config.yaml ('tamizaje', 'diagnóstico') usados de forma pervasiva en la UI desplegada (web + Android)

- **Severidad:** alta · **Componente:** Ética/Legal · **Categoría:** coherencia · **Esfuerzo:** M · **Confianza:** sin-verif
- **Archivo:** `config.yaml:147 (prohibit_terms) vs. dashboard/frontend/src/components/Login.jsx:6,42,46,69; App.jsx:58,60,232; Epidemiologia.jsx:101,137,165,172; Summary.jsx:176; Configuracion.jsx:40,42,47; android-app/.../MainActivity.kt:245,485,1108,1118`
- **Evidencia:** config.yaml define ethics.prohibit_terms: ['tamizaje','diagnostico','detecta anemia'] y recommended_terms: ['clasificacion binaria','prototipo academico']. Sin embargo la UI los incumple sistemáticamente: Login.jsx:6 ['Tamizaje no invasivo'], Login.jsx:46 ['Tamizaje de anemia infantil, con evidencia auditable.'], App.jsx:232 ['Tamizaje'], Epidemiologia.jsx:137 ['Tamizajes'], Configuracion.jsx:42 ['Detección no invasiva de anemia infantil']. En Android: MainActivity.kt:245 ['Plataforma de tamizaje + provenance'], :485 ['Tamizaje no invasivo de anemia...'], :1108 ['COMPROBANTE DE TAMIZAJE DE ANEMIA']. La regla ética que el propio proyecto se autoimpone (evitar connotación clínica/de cribado poblacional sin validación) se viola en cada superficie de usuario.
- **Recomendación:** Reemplazar globalmente los términos prohibidos por los recomendados en TODA la UI desplegada: 'tamizaje'→'clasificación binaria asistida'/'estimación', 'Detección de anemia'→'clasificación binaria (prototipo académico)'. Añadir un test/CI lint que falle si aparecen prohibit_terms en frontend/ y strings.xml (la regla ya está en config.yaml; falta hacerla ejecutable). Documentar la decisión de redacción como nota o ADR.

### 🟠 [20] DNI y nombre de menores almacenados en TEXTO PLANO en Postgres (protección asimétrica vs. cifrado en Android)

- **Severidad:** alta · **Componente:** Ética/Legal · **Categoría:** seguridad · **Esfuerzo:** M · **Confianza:** sin-verif
- **Archivo:** `dashboard/backend/app/models.py:78-79; dashboard/backend/app/main.py:33-34; dashboard/backend/app/provenance_api.py:165-166,194-195`
- **Evidencia:** models.py:78-79 declara `dni: Mapped[str|None] = mapped_column(String(20))` y `patient_name: ...String(160)` sin cifrado; el comentario dice 'PII OPCIONAL (Ley 29733/CEI)... Solo usar con consentimiento' pero NO se cifra. provenance_api.py:154-167 los inserta tal cual y get_chain (:184-198) los devuelve en claro vía GET /api/provenance/{device_id}. En contraste, el lado Android (LocalStore.kt:9,83 + docstring:18-20) cifra TODA la base con SQLCipher AES-256 'datos biometricos sensibles de menores, Ley 29733'. Resultado: la PII de menores viaja desde un almacén cifrado en el dispositivo a un almacén EN CLARO en el servidor. Cualquier dump de la BD o acceso de lectura del rol supervisor expone DNI+nombre de menores.
- **Recomendación:** Cifrar la PII en reposo en el backend (p.ej. cifrado a nivel de columna con clave gestionada, o pgcrypto), simétrico con la decisión SQLCipher de Android (ADR 0010). Alternativamente, almacenar solo un seudónimo/hash con sal del DNI si el caso de uso lo permite. Restringir los campos dni/patient_name en las respuestas GET a rol admin y omitirlos por defecto. Documentar como ADR el modelo de protección de PII servidor↔cliente.

### 🟠 [21] GPS de precisión fina capturado automáticamente sin consentimiento y adjuntado a registros 'anónimos' (riesgo de re-identificación de menores)

- **Severidad:** alta · **Componente:** Ética/Legal · **Categoría:** etica · **Esfuerzo:** M · **Confianza:** sin-verif
- **Archivo:** `android-app/.../MainActivity.kt:438,444-451,562-566,617-621,1087-1096,1112; dashboard/backend/app/provenance_api.py:298-319`
- **Evidencia:** MainActivity.kt:448-451 (LaunchedEffect) solicita permiso de ubicación y ejecuta lastLocation(context) AUTOMÁTICAMENTE al abrir la pantalla, antes de cualquier acción del usuario. El GPS se adjunta a CADA registro vía signAndSave (:562-566) — el gate `if (consent)` solo aplica a dni/patientName, NO a gps. shareComprobante:1112 y el mapa epidemiológico imprimen lat/lng con 5 decimales ('%.5f' ≈ precisión de ~1 m). El comentario :444 dice 'geolocalizar el tamizaje (alimenta el mapa epidemiológico)'. Para un menor evaluado en una posta rural pequeña, una coordenada de ~1 m + fecha + resultado de anemia puede re-identificar al individuo, contradiciendo la 'anonimización por defecto' que declara la tesis (03_metodologia.tex:357) y comprometiendo la minimización de datos exigida por Ley 29733 para datos sensibles de salud de menores.
- **Recomendación:** (1) No capturar GPS automáticamente; pedirlo explícitamente con su propio consentimiento o desactivarlo por defecto. (2) Reducir la precisión almacenada/transmitida (truncar a 2-3 decimales o agregar por región/distrito) para vigilancia epidemiológica sin geolocalización individual. (3) Tratar lat/lng como PII y NO adjuntarlos a registros marcados anónimos. (4) Reflejar esta salvaguarda en la sección ética de tesis/paper.

## Apéndice — Medias, Bajas e Info (por componente)

### Android

- 🟡 **La clave de firma NO exige ni verifica respaldo en hardware (TEE/StrongBox): la garantía 'no extraíble' no está asegurada** — `android-app/app/src/main/java/pe/edu/upeu/anemia/provenance/KeystoreSigner.kt:32-39 (KeyGe` — _Tras generar/cargar la clave, consultar KeyInfo (KeyFactory.getKeySpec(privateKey, KeyInfo::class.java)) y registrar/propagar el nivel real: en API 31+ usar getSecurityLevel() (SEC_ (M)
- 🟡 **usesCleartextTraffic=true global sin networkSecurityConfig: JWT y PII de menores viajan sobre HTTP** — `android-app/app/src/main/AndroidManifest.xml:17 (android:usesCleartextTraffic="true")` — _Añadir res/xml/network_security_config.xml con cleartextTrafficPermitted=false por defecto y un domain-config que permita cleartext SOLO para 10.0.2.2/localhost (debug). Referencia_ (M)
- 🟡 **Credenciales por defecto (admin/admin123) hardcodeadas y mostradas en la pantalla de login** — `android-app/app/src/main/java/pe/edu/upeu/anemia/MainActivity.kt:317-321` — _Eliminar el texto de credenciales de la build de release (gatearlo con BuildConfig.DEBUG si se quiere conservar para demo local). Asegurar en el backend que admin/admin123 sea solo_ (S)
- 🟡 **Dependencia de seguridad en versión alpha en ruta crítica (cifrado de PII de menores)** — `android-app/app/build.gradle.kts:86 (androidx.security:security-crypto:1.1.0-alpha06)` — _Fijar a la última estable 1.0.0 si la API usada lo permite, o documentar explícitamente (ADR) por qué se usa la alpha y planificar migración a androidx.security:security-crypto est_ (S)
- 🟡 **Captura por cámara genera un hash de imagen NO reproducible (rompe la garantía de provenance sobre la imagen real)** — `android-app/app/src/main/java/pe/edu/upeu/anemia/MainActivity.kt:453-462 y 1147-1153 (toJp` — _Sustituir TakePicturePreview por TakePicture() con un archivo destino (FileProvider) y leer los bytes ORIGINALES del archivo para imageSha256 (igual que el flujo de galería). Tras _ (M)
- 🔵 **Release sin ofuscación/optimización R8 (isMinifyEnabled=false) y sin reglas de keep** — `android-app/app/build.gradle.kts:23-31; android-app/app/proguard-rules.pro:1-4` — _Para el build de release final, activar isMinifyEnabled=true + shrinkResources, y añadir reglas keep para TFLite (org.tensorflow.lite.**), Retrofit/Gson (modelos de datos) y SQLCip_ (M)
- 🔵 **Manejo de errores de login y sync demasiado opaco: no distingue credenciales inválidas, token expirado ni fallo de red** — `android-app/app/src/main/java/pe/edu/upeu/anemia/MainActivity.kt:298-299; net/BackendClien` — _Mapear códigos HTTP a mensajes (401→credenciales/token caducado, 403→rol insuficiente, timeout→conexión). En autoSync, detectar 401 y limpiar la sesión (Auth.clear) para forzar re-_ (S)
- 🔵 **Redimensionado de imagen en cliente (createScaledBitmap bilineal) puede divergir del resize de entrenamiento, afectando reproducibilidad de la inferencia** — `android-app/app/src/main/java/pe/edu/upeu/anemia/ml/AnemiaClassifier.kt:37-51` — _Documentar (ADR) el método de resize objetivo y, si se busca paridad, replicar en cliente el mismo interpolador/antialiasing que el pipeline de entrenamiento (o medir el delta de p_ (M)
- ⚪ **Singleton de BD y passphrase residen en memoria durante toda la vida del proceso, sin posibilidad de zeroización** — `android-app/app/src/main/java/pe/edu/upeu/anemia/db/LocalStore.kt:31-32, 54-70, 83` — _Considerar manejar la passphrase como CharArray/ByteArray y limpiarla tras abrir; cerrar el SQLiteDatabase y anular el singleton en onTrimMemory/logout cuando aplique. Para la tesi_ (S)
- ⚪ **El comprobante compartido se envía como texto plano por Intent del sistema; riesgo bajo de fuga de contexto clínico** — `android-app/app/src/main/java/pe/edu/upeu/anemia/MainActivity.kt:1098-1127 (shareComproban` — _Evaluar reducir la precisión de las coordenadas en el comprobante (o hacerlas opcionales) y advertir al usuario de que el comprobante puede contener ubicación. Mantener la exclusió_ (S)

### Backend

- 🟡 **CORS totalmente abierto (allow_origins=['*'] + métodos/headers '*') en backend con PII de menores** — `dashboard/backend/app/main.py:64-69` — _Leer los orígenes permitidos de una env var (p.ej. CORS_ORIGINS, lista separada por comas) y restringir a los dominios del dashboard en producción; limitar allow_methods a los usad_ (S)
- 🟡 **Sin límites de tamaño en campos de entrada (public_key_pem, signature, record_json, name): DoS por payload** — `dashboard/backend/app/schemas.py:12-48` — _Añadir max_length razonables: public_key_pem (~2 KB), signature/block_hash/image_sha256/model_sha256 con patrón hex y longitud fija (64 o 128 hex chars vía Field(pattern=...)), pat_ (M)
- 🟡 **Gap: tokens JWT sin revocación/invalidación ni 'jti'; cambio de contraseña/rol no invalida sesiones** — `dashboard/backend/app/security.py:52-75 ; dashboard/backend/app/auth_api.py:48-58` — _Añadir 'iat' al token y un campo 'token_valid_after'/'password_changed_at' en User; rechazar tokens con iat anterior. Alternativa: lista de revocación (jti) en BD/Redis. Como mínim_ (M)
- 🔵 **Validación de dominio ausente: lat/lng sin rango, dni sin formato, prediction sin enum** — `dashboard/backend/app/schemas.py:36-56 ; dashboard/backend/app/provenance_api.py:298-319` — _Field(ge=-90,le=90) y ge=-180,le=180 para lat/lng; dni con `pattern=r'^\d{8}$'`; prediction como Literal['anemia','normal'] (o Enum) en RecordIn. Esto endurece la entrada y hace ro_ (S)
- 🔵 **Conteo de anemia en /api/summary es frágil: depende del espaciado exacto del JSON serializado** — `dashboard/backend/app/provenance_api.py:245-247` — _Persistir 'prediction' como columna propia indexada (poblada en submit_block desde el record verificado) y agregar con GROUP BY/SUM(CASE WHEN prediction='anemia') en vez de LIKE so_ (M)
- 🔵 **DDL con f-string en _migrate_geo_columns (sin Alembic) — seguro hoy, pero patrón a evitar y migración no versionada** — `dashboard/backend/app/main.py:27-41 ; dashboard/backend/app/db.py:5-6` — _Migrar a Alembic (ya está en requirements) para migraciones versionadas y reproducibles (acorde a los valores del proyecto). Mientras tanto, acotar el except a la excepción específ_ (M)
- 🔵 **Gap: sin pin de versión base de la imagen ni usuario no-root en el Dockerfile del backend** — `dashboard/backend/Dockerfile:4 ; dashboard/backend/Dockerfile:25-33` — _Fijar la base con digest (`python:3.10-slim@sha256:...`) para reproducibilidad. Crear un usuario sin privilegios (`adduser --system app`) y `USER app` antes del CMD. Acorde a la re_ (S)
- ⚪ **/version expone PYTHONHASHSEED (fuga menor de información de entorno)** — `dashboard/backend/app/main.py:89-97` — _Eliminar python_hash_seed de la respuesta pública (o exponerlo solo bajo auth/diagnóstico). Mantener version/project es suficiente para el build metadata._ (S)

### DevOps

- 🟡 **Imágenes base sin pinning por digest: la reproducibilidad 'bit-exact' depende de tags mutables** — `Dockerfile:5; dashboard/backend/Dockerfile:4; dashboard/frontend/Dockerfile:7,15; docker-c` — _Anclar cada base por digest, p.ej. `FROM tensorflow/tensorflow:2.15.0-gpu@sha256:<digest>` (obtener con `docker buildx imagetools inspect tensorflow/tensorflow:2.15.0-gpu`). Manten_ (M)
- 🟡 **Contenedores corren como root: backend y frontend exponen servicios de red sin usuario no privilegiado** — `dashboard/backend/Dockerfile (sin USER, CMD uvicorn como root); dashboard/frontend/Dockerf` — _Añadir un usuario no-root en backend y frontend, p.ej. en backend tras instalar deps: `RUN useradd -m -u 10001 appuser && chown -R appuser /app` y `USER appuser`; en el frontend us_ (M)
- 🟡 **CI no cubre frontend (build/lint) ni Android (assemble/lint): regresiones de OE5/OE6/OE7-frontend pasan sin detección** — `.github/workflows/ci.yml (jobs: python-lint, python-tests, docker-build, markdown-lint); f` — _Añadir un job `frontend` (`actions/setup-node@v4`, `cache: npm`, `working-directory: dashboard/frontend`, `npm ci`, `npm run build`; opcionalmente eslint si se configura) y, si el _ (M)
- 🟡 **Defaults de credenciales débiles en docker-compose (changeme / change_me_in_production)** — `docker-compose.yml:46-47 (JWT_SECRET y DATABASE_URL), :78 (POSTGRES_PASSWORD)` — _Eliminar los defaults sensibles para forzar configuración explícita: usar `${DB_PASSWORD:?DB_PASSWORD requerido}` y `${JWT_SECRET:?JWT_SECRET requerido}` (Compose aborta con mensaj_ (S)
- 🟡 **CI/pre-commit sin escaneo de secretos ni de vulnerabilidades de dependencias** — `.github/workflows/ci.yml (sin gitleaks/pip-audit/safety/bandit); .pre-commit-config.yaml:1` — _Añadir a CI: (1) gitleaks (`gitleaks/gitleaks-action`) para escanear secretos en cada PR; (2) `pip-audit` sobre ambos requirements (`pip install pip-audit && pip-audit -r requireme_ (M)
- 🔵 **El backend carece de .dockerignore: COPY . . filtra .pytest_cache (y arriesga incluir artefactos/credenciales locales)** — `dashboard/backend/Dockerfile:25 (COPY . .); falta dashboard/backend/.dockerignore` — _Crear dashboard/backend/.dockerignore con al menos: `.pytest_cache/`, `__pycache__/`, `*.pyc`, `.env`, `.env.*`, `*.key`, `*.pem`, `.coverage`, `htmlcov/`, `tests/` (si no se neces_ (S)
- 🔵 **El badge 'reproducible bit-exact' del README sobre-promete frente al determinismo real (ops GPU desactivado)** — `README.md:8 (badge), :22 (sección 'Reproducibilidad bit-exact'); src/utils/seed.py:20,26-3` — _Matizar la redacción para que sea defendible: el código ya es honesto; el README debería seguirlo. Cambiar el claim a algo como 'reproducibilidad por semilla (seed=42) y entorno fi_ (S)
- ⚪ **Servicio ml de desarrollo (tail -f /dev/null) con restart: unless-stopped y sin healthcheck** — `docker-compose.yml:34 (restart en ml) y :4-34 (servicio ml, sin healthcheck); :84 (solo db` — _Menor: cambiar `restart` del servicio ml a `no` o `on-failure`, y para el frontend usar `depends_on: backend: { condition: service_healthy }` aprovechando el HEALTHCHECK ya definid_ (S)

### Docs

- 🟡 **CITATION.cff desactualizado: arquitectura y stack XAI contradicen ADR 0013 y ADR 0014** — `CITATION.cff:31,33 vs docs/decisions/0013-efficientnetv2b0-en-lugar-de-lite0.md y 0014-xai` — _En CITATION.cff cambiar 'EfficientNet-Lite0' → 'EfficientNetV2B0' (linea 31) y 'Captum Integrated Gradients' → 'Integrated Gradients (TF nativo)' o eliminar 'Captum' (linea 33), al_ (S)
- 🟡 **CITATION.cff presenta SUS n>=12 + UMUX-Lite como realizado, pero es trabajo futuro (incoherente con el propio README)** — `CITATION.cff:36-37 vs README.md:20` — _En CITATION.cff marcar SUS/UMUX-Lite como trabajo futuro o retirarlos del abstract de capacidades implementadas, en coherencia con README.md:20. Si UMUX-Lite ni siquiera aparece en_ (S)
- 🟡 **README.md omite src/provenance/ de la estructura (el aporte #4 no aparece en el árbol)** — `README.md:74-81` — _Añadir 'provenance/ # OE6 (ECDSA + hash chain + FHIR R4)' al árbol de src/ en README.md y corregir el comentario de src/ a 'OE1-OE4, OE6, OE8'. Idealmente añadir el comando reprodu_ (S)
- 🟡 **README.md lista solo 10 de 18 ADRs; faltan los 8 ADRs de implementación (0011-0018)** — `README.md:118-131 vs docs/decisions/README.md:29-38` — _Añadir ADR 0011-0018 a la lista de 'Decisiones tecnicas' del README, o reemplazar la lista manual por un enlace a docs/decisions/README.md (que ya es la tabla canónica y está al dí_ (S)
- 🟡 **Ni README ni QUICKSTART mencionan la plataforma de autenticación (login/roles, ADR 0018), una decisión grande y visible** — `README.md (todo) y QUICKSTART.md (todo) vs docs/decisions/0018-plataforma-auth-jwt-roles.m` — _Añadir a QUICKSTART una sección 'Acceso al dashboard' (URL, usuario admin por defecto admin/admin123, recordatorio de cambiarlo) y a README la mención del componente de plataforma/_ (S)
- 🟡 **.env.example no incluye ADMIN_USERNAME/ADMIN_PASSWORD usados por el seed de admin (ADR 0018)** — `.env.example:1-26 vs dashboard/backend/app/security.py:94-95 y docs/decisions/0018-platafo` — _Añadir a .env.example las variables 'ADMIN_USERNAME=admin' y 'ADMIN_PASSWORD=cambiar_por_clave_segura' con un comentario advirtiendo que el default expone credenciales conocidas. C_ (S)
- 🔵 **ADR 0017 sigue con 'Estado: aceptado' aunque fue reemplazado por ADR 0018 (incoherencia de estado)** — `docs/decisions/0017-autenticacion-backend-tofu.md:4 vs docs/decisions/README.md:37 y 0018-` — _Cambiar el header de ADR 0017 a 'Estado: reemplazado por ADR-0018' (la convención permite editar el campo Estado al ser superado; el resto del ADR permanece inmutable). Así el lect_ (S)
- 🔵 **ADR 0018 no sigue el formato de _template.md (campos de cabecera distintos, sin sección 'Alternativas consideradas', viñetas con emoji)** — `docs/decisions/0018-plataforma-auth-jwt-roles.md:1-53 vs docs/decisions/_template.md` — _Reformatear ADR 0018 al _template.md: añadir campo Autores, normalizar 'Estado: aceptado', convertir las viñetas emoji en subsecciones Positivas/Negativas/Neutras, y agregar 'Alter_ (S)
- 🔵 **Inconsistencia interna en README/QUICKSTART: el árbol de src/xai etiqueta 'Captum + Quantus' contra el aporte #3 (TF nativo) del mismo README** — `README.md:78 y QUICKSTART.md:76 vs README.md:18` — _Cambiar el comentario del árbol en README.md:78 y QUICKSTART.md:76 a 'OE4 (HiResCAM + Integrated Gradients TF-nativo + Quantus opcional)' para no contradecir el aporte #3 ni ADR 00_ (S)
- 🔵 **Decisiones de UI no documentadas como ADR: dark mode y arquitectura SPA multi-vista del dashboard** — `dashboard/frontend/src/App.jsx:111-117,281-286 (dark mode) y src/components/ (15 vistas) —` — _Crear un ADR breve (p.ej. 0019) que registre la evolución del dashboard a SPA multi-vista con tema claro/oscuro y paleta clínica, o ampliar ADR 0018 con una sección de UI. No es bl_ (S)
- 🔵 **QUICKSTART.md desactualizado: 'frontend React (proximamente)', '10 ADRs base' y referencia a 'make verify'/tag inicial ya superados** — `QUICKSTART.md:82,89,159-167` — _Actualizar QUICKSTART: quitar '(proximamente)' del frontend, cambiar '10 ADRs base' por '18 ADRs (ver docs/decisions/README.md)', y mover/recortar la sección 'Tag inicial' de OE0 (_ (S)

### Frontend

- 🟡 **XSS almacenado vía popups de Leaflet que interpolan device_id sin sanitizar** — `dashboard/frontend/src/components/Epidemiologia.jsx:84-88 y :99-103 (bindPopup con templat` — _No construir HTML por concatenación en bindPopup. Opción A: pasar un elemento DOM creado con textContent (p.ej. crear nodos y usar el.textContent = p.device_id). Opción B: escapar _ (S)
- 🟡 **Credenciales por defecto admin/admin123 impresas en la pantalla de login** — `dashboard/frontend/src/components/Login.jsx:90 (<p className="login-hint">Acceso por defec` — _Eliminar el hint en producción (mostrarlo solo si import.meta.env.DEV) y forzar cambio de contraseña en el primer inicio de sesión del admin por defecto. Documentar el credential b_ (S)
- 🟡 **Sin error boundary global: un error de render deja la app en blanco** — `dashboard/frontend/src/main.jsx:6-10 (render directo de <App/> sin ErrorBoundary); dashboa` — _Envolver <App/> (o cada sección) en un ErrorBoundary que muestre un fallback ('Algo salió mal, recargar') y registre el error. Bajo esfuerzo y mejora notable de robustez para una d_ (S)
- 🔵 **JWT almacenado en localStorage (exfiltrable ante cualquier XSS)** — `dashboard/frontend/src/api.js:5-19 (TOKEN_KEY='anemia_token'; getToken/setToken/clearToken` — _Para el alcance de tesis es aceptable documentarlo como ADR con su trade-off (simplicidad vs. cookie HttpOnly+SameSite que requeriría CSRF handling). Si se busca robustez: emitir e_ (M)
- 🔵 **Caída del backend: degradación silenciosa y sin acción de reintento clara** — `dashboard/frontend/src/App.jsx:136-168 (refresh setea error genérico; polling cada 20s) y ` — _Unificar el estado de conexión: cuando version sea null (offline), mostrar un banner global claro ('Sin conexión con el servidor — reintentando…') y un enlace 'Reintentar ahora'. O_ (M)
- 🔵 **Refetch N+1 en Evaluaciones y Epidemiología (fetchAllRecords) reintroduce el patrón que /api/summary venía a resolver** — `dashboard/frontend/src/lib/records.js:4-5 (Promise.all sobre devices llamando api.chain po` — _Exponer en el backend un endpoint agregado que entregue los registros necesarios para la tabla/mapa (o ampliar /api/summary) y consumirlo desde Evaluaciones/Epidemiología, eliminan_ (M)
- 🔵 **Elementos clicables sin semántica de botón / tecla Espacio sin preventDefault** — `dashboard/frontend/src/components/DeviceList.jsx:25-32 (<li role="button" tabIndex=0 onKey` — _En DeviceList, hacer `onKeyDown={(e) => { if (e.key==='Enter'\|\|e.key===' ') { e.preventDefault(); onSelect(d.device_id); } }}`. Idealmente migrar el item a un <button> nativo den_ (S)
- 🔵 **Mapa interactivo (role=application) sin alternativa de datos accesible equivalente** — `dashboard/frontend/src/components/Epidemiologia.jsx:154-159 (div role="application" aria-l` — _Añadir junto al mapa una tabla/lista accesible (puede ser visualmente discreta o sr-only) con las mismas filas: zona, prevalencia %, nº de tamizajes y estado de alerta, derivada de_ (S)
- 🔵 **Validación de formularios apoyada solo en HTML/disabled; sin feedback de campo ni manejo de DNI** — `dashboard/frontend/src/components/Login.jsx:80-89 (inputs sin required, solo botón disable` — _Homogeneizar: marcar required en los inputs de login, y asociar mensajes de error a su campo con aria-describedby/aria-invalid para que los lectores de pantalla los anuncien. Cuand_ (S)

### ML/Metodología

- 🟡 **Umbral de decision fijo en 0.5 sin seleccion de punto de operacion en validacion** — `src/training/benchmark.py:165; src/fusion/ablation.py:63; src/evaluation/consolidate.py:86` — _Seleccionar el umbral en el set de VALIDACION (no test) optimizando un criterio explicito (Youden J sobre la ROC, o F1 maximo, o un recall minimo clinico si se prioriza no perder c_ (M)
- 🟡 **Umbrales de QC calibrados sobre las 710 imagenes (todo el dataset) -> leve fuga hacia test** — `config.yaml:27-36; docs/decisions/0011-qc-thresholds-cp-anemic.md` — _Documentar esta dependencia como limitacion menor y, idealmente, fijar los umbrales de QC por criterios fisicos/literatura (no por percentiles del propio dataset) o derivarlos de u_ (S)
- 🔵 **Incoherencia entre stratify_by de config (anemia,gender) y lo que el pipeline realmente estratifica (anemia,gender,age_bin)** — `config.yaml:41 (stratify_by: [anemia, gender]); src/preprocessing/pipeline.py:133 (tuple(p` — _Hacer que el config sea la unica fuente de verdad: poner stratify_by: [anemia, gender, age_bin] en config.yaml y que pipeline.py use exactamente part_cfg['stratify_by'] sin concate_ (S)
- 🔵 **Logica de doble-compilacion fragil en train_model (getattr default True invertido)** — `src/training/trainer.py:137-138` — _No depender de un atributo privado. Usar la API publica `model.compiled` (Keras 3) o comprobar `model.optimizer is None`, o simplemente compilar siempre dentro de train_model (idem_ (S)
- 🔵 **reseed antes de cada config de ablacion no garantiza barajado identico por reshuffle_each_iteration** — `src/fusion/ablation.py:131 (fix_seeds(seed) por config); src/training/data_pipeline.py:172` — _Para garantizar el MISMO orden de datos entre configs, construir los datasets ANTES de construir los modelos, o reseedear inmediatamente antes de cada `.shuffle`. Para la comparaci_ (M)
- 🔵 **Potencia estadistica limitada (n=102) reconocida en codigo pero el config la sobreestima** — `src/evaluation/stats.py:144-155 + consolidate.py:135-143 (reconocen n=102); config.yaml:11` — _Corregir power_analysis en config.yaml para que refleje n=102 (o el esquema de CV si se implementa) y eliminar la referencia a 'h>=0.45 con n=142/fold' si no se calcula el h de Coh_ (S)

### Paper/Tesis

- 🟡 **DOI y autoria de CP-AnemiC inconsistentes entre el paper y la tesis** — `C:/Nueva carpeta (18)/short-paper/referencias.bib:6-14 vs C:/Nueva carpeta (18)/overleaf-t` — _Decidir la cita canonica (el articulo MNTD 10.1016/j.medntd.2023.100244 es el verificado en la consigna) y usar el MISMO DOI, titulo, tipo de entrada y lista de autores en ambos do_ (S)
- 🟡 **Cita de la version espanola del SUS (salamanca_hervas2020) es un marcador sin datos pero se cita en la metodologia como referencia real** — `C:/Nueva carpeta (18)/overleaf-tesis/referencias.bib:163-170 y 03_metodologia.tex:312-315` — _Completar la referencia real de la adaptacion espanola del SUS (autor, revista, ano, DOI) o, si no se localiza, citar el SUS original (brooke1996sus, que si esta) y declarar la tra_ (S)
- 🟡 **Inconsistencia en la codificacion del genero: 'one-hot [M,F] aporta 3 dimensiones' contradice el JSON (2 dims)** — `C:/Nueva carpeta (18)/overleaf-tesis/secciones/03_metodologia.tex:219-221 vs oe3_ablation_` — _Corregir a '2 dimensiones' (o aclarar si se referia al vector completo edad+genero = 3: 1 de edad + 2 de genero). Alinear el texto con oe3_ablation_rgb.json (A1 dims=1, A2 dims=2, _ (S)
- 🟡 **TODOs pendientes que afectan verificabilidad academica (prevalencia, URL repo, latencia fisica, etica, abstract EN, antecedentes SLR)** — `C:/Nueva carpeta (18)/short-paper/secciones/01_introduccion.tex:3, 03_metodologia.tex:67-6` — _Mantener la lista de \TODO como deuda controlada (correcto que no se inventen datos). Prioridad antes de defensa: completar prevalencia MINSA/ENDES con cita real, decidir URL del r_ (M)
- 🔵 **Afirmacion de '18 ADR' en la metodologia no verificable contra artefactos del repo entregados** — `C:/Nueva carpeta (18)/overleaf-tesis/secciones/03_metodologia.tex:52-54` — _Verificar el numero exacto de ADR en docs/adr (o equivalente) del repositorio y ajustar la cifra, o redactar de forma generica ('se documentan las decisiones de diseno como ADR') s_ (S)
- ⚪ **Coherencia narrativa paper vs codigo: lo afirmado coincide con lo implementado (sin sobreafirmacion) — verificacion positiva** — `C:/Nueva carpeta (18)/short-paper/secciones/04_resultados.tex:7-68; 05_discusion.tex:3-5; ` — _Ninguna correccion necesaria en estos puntos; mantener este nivel de honestidad. Util como evidencia de integridad para la defensa._ (S)

### Provenance

- 🟡 **La garantía 'clave en TEE/StrongBox' se afirma pero no se configura ni se verifica en código** — `android-app/app/src/main/java/pe/edu/upeu/anemia/provenance/KeystoreSigner.kt:32-39; docs/` — _1) Añadir setIsStrongBoxBacked(true) con try/catch StrongBoxUnavailableException y reintento sin StrongBox, tal como decide el ADR. 2) Tras getOrCreateKeyPair(), obtener KeyInfo (K_ (M)
- 🟡 **No existe test que verifique bytes canónicos idénticos entre Python y Kotlin (contrato de firma cross-platform)** — `android-app/app/src/main/java/pe/edu/upeu/anemia/provenance/Canonical.kt:22-61; src/proven` — _Crear un golden-vector compartido: un JSON de casos (incluyendo control chars, comillas, backslash, no-ASCII y un par surrogate/emoji) con su canonical_bytes y su SHA-256 esperados_ (M)
- 🟡 **Non-repudiation acotada: TOFU permite enrolar dispositivos nuevos sin auth y device_id lo elige el cliente** — `dashboard/backend/app/provenance_api.py:89-110; android-app/.../Provenance.kt:111-118 (dev` — _Para cerrar el binding criptográfico real: (1) Play Integrity / Key Attestation en el enroll y verificación de la cadena de certificados del Keystore en el servidor (atar la clave _ (L)
- 🟡 **model_id inconsistente entre Android (firmado), contrato Python y demo/tests** — `android-app/.../Provenance.kt:71 (MODEL_ID='mobilenet_v3_small_rgb_fp16'); src/provenance/` — _Unificar la nomenclatura del model_id en una única fuente de verdad (p.ej. derivarlo del nombre/hash del .tflite desplegado) y alinear run.py, los tests y la doc al modelo realment_ (S)
- 🟡 **El recurso FHIR Provenance R4 tiene desviaciones de la especificación (signature.type, entity.role, agent.type)** — `src/provenance/fhir.py:54-92` — _1) Separar algoritmo de tipo: poner el OID de algoritmo donde corresponda (o como extensión) y usar en signature.type un code del value set de tipos de firma R4. 2) Validar el recu_ (M)
- 🟡 **Captura por cámara firma un thumbnail re-encodeado: image_sha256 no es reproducible ni corresponde a la imagen real** — `android-app/.../MainActivity.kt:458 (toJpegBytes) y 1152-1153; android-app/.../Provenance.` — _Sustituir TakePicturePreview por TakePicture con un Uri de archivo (FileProvider) y hashear los bytes del archivo full-res guardado (igual que la galería). Mientras tanto, marcar e_ (M)
- 🔵 **Ordenamiento de claves en Kotlin usa orden de unidades UTF-16, no de code-points como Python sort_keys** — `android-app/app/src/main/java/pe/edu/upeu/anemia/provenance/Canonical.kt:31 (sortedBy { it` — _Documentar como invariante del contrato que TODAS las claves del payload firmado deben ser ASCII (lo son), y/o ordenar por code-point en Kotlin (p.ej. comparar por List<Int> de cod_ (S)
- 🔵 **ECDSA: firma no determinista y sin normalización low-S (maleabilidad de firma)** — `src/provenance/keys.py:46-48; android-app/.../KeystoreSigner.kt:50-55` — _Documentar que la firma NO se usa como identificador (lo es block_hash) — ya es el caso. Opcionalmente, normalizar a low-S en el servidor antes de almacenar/indexar y/o exigir RFC _ (S)
- 🔵 **Esquema de la API no valida el formato de hashes/probabilidad del payload firmado** — `dashboard/backend/app/schemas.py:22-33; dashboard/backend/app/provenance_api.py:56-63` — _Añadir validadores Pydantic: regex ^[0-9a-f]{64}$ para los sha256, patrón ^\d+\.\d{6}$ para probability, y validación de timestamp ISO-8601 UTC. Rechazar (422) antes de tocar la cr_ (S)
- ⚪ **Inconsistencia documental: docstrings hablan de OE6/OE5 'Fase 4' mientras el contrato y el código viven en OE6/OE7** — `android-app/.../Canonical.kt:6 ('OE5 Fase 4'); KeystoreSigner.kt:15 ('OE5 Fase 4, ADR 0004` — _Unificar las etiquetas de OE en los docstrings (mismo objetivo para ambas implementaciones del mismo contrato) y referenciar cruzadamente canonical.py <-> Canonical.kt y keys.py <-_ (S)

### Tests/CI

- 🟡 **Cero tests en la app Android pese a tener scaffolding de testing declarado** — `android-app/app/build.gradle.kts:91-93 (testImplementation junit, androidTest runner); and` — _Añadir tests JVM puros en android-app/app/src/test/java: (1) MetadataContractTest comparando vectorA3 contra valores esperados del contrato (mismos casos que tests/test_fusion.py T_ (M)
- 🟡 **El endpoint PATCH /api/users/{id} (update_user) no tiene ninguna prueba** — `dashboard/backend/app/auth_api.py:86-108 (update_user); dashboard/backend/app/tests/test_a` — _Añadir tests: admin PATCHea role de un usuario y verifica que el nuevo rol cambia sus permisos; PATCH is_active=false y comprobar que ese usuario ya no puede loguear (401); PATCH a_ (S)
- 🟡 **CI sin umbral mínimo de cobertura: pytest-cov solo reporta, no falla** — `.github/workflows/ci.yml:71; pyproject.toml:72-83 (sección coverage sin fail_under)` — _Definir un umbral realista (p.ej. `[tool.coverage.report] fail_under = 80`) y añadir `--cov-fail-under` en CI. Medir también el backend (--cov=dashboard/backend/app en su job). Si _ (S)
- 🟡 **Frontend (React/Vite) sin ningún test ni paso de build/test en CI** — `dashboard/frontend/package.json:7-11 (scripts: dev/build/preview, sin 'test'); .github/wor` — _Mínimo viable: añadir un job CI que ejecute `npm ci && npm run build` en dashboard/frontend para garantizar que compila. Idealmente, agregar Vitest + React Testing Library con 2-3 _ (M)
- 🟡 **No se testea la inferencia cuantizada on-device (AnemiaClassifier.kt) ni la equivalencia de predicción Python↔Android** — `android-app/.../ml/AnemiaClassifier.kt (sin test); tests/test_training.py:201-237 (cuantiz` — _Definir una imagen de prueba determinista (p.ej. patrón fijo o un JPEG commiteado), correr TFLiteRunner (Python) y registrar la prob esperada en un fixture; añadir test instrumenta_ (L)
- 🔵 **El job docker-build no incluye smoke test de la imagen del backend ni levanta los servicios** — `.github/workflows/ci.yml:92-102` — _Añadir un smoke test del contenedor backend: `docker run -d -p 8000:8000 anemia-backend:ci` y un curl a /healthz (o ejecutar pytest dentro de la imagen). Opcionalmente un job que h_ (S)
- 🔵 **Tests de fidelidad XAI (deletion/insertion) verifican longitud pero no la dirección esperada del comportamiento** — `tests/test_xai.py:170-181 (test_deletion_insertion_length, test_faithfulness_keys)` — _Con un heatmap sintético perfectamente alineado a una región que el modelo usa, asegurar deletion_auc < insertion_auc (o un caso degenerado controlado). Si la aleatoriedad del mode_ (M)

### XAI

- 🟡 **No existe atribución pixel-level axiomática sobre la IMAGEN de conjuntiva (núcleo de la tesis)** — `src/xai/integrated_gradients.py:26-66 (IG solo sobre metadata); src/xai/cam.py:110 (CAM 7x` — _Implementar IG (o un método de fidelidad fuerte como guided IG / SmoothGrad / RISE) SOBRE los píxeles de la imagen del modelo solo-imagen, con baseline justificado (negro tras incl_ (M)
- 🟡 **La ventaja de HiResCAM sobre Grad-CAM (justificación central de ADR 0005) no se demuestra empíricamente** — `docs/decisions/0005-hirescam-en-lugar-de-gradcam.md:15-19; docs/decisions/0014...md:68-85;` — _Ejecutar el trabajo futuro ya identificado: generar HiResCAM y Grad-CAM en una capa intermedia del backbone (p.ej. un bloque previo al último) y mostrar empíricamente la divergenci_ (M)
- 🔵 **Métricas de fidelidad débiles y con relación invertida (deletion ≥ insertion), no declaradas como débiles en el paper** — `results/reports/oe4_xai_rgb.json:13-21; short-paper/secciones/04_resultados.tex:60; src/xa` — _1) En metrics.py, normalizar deletion/insertion respecto a la predicción inicial (e.g. dividir la curva por scores[0]) o reportar el drop relativo, como hace RISE/Petsiuk; document_ (S)
- 🔵 **build_grad_model asume topología estrictamente secuencial; rompe silenciosamente con skip-connections o cabezas multi-rama** — `src/xai/cam.py:60-73` — _Tras construir grad_model, verificar que su salida de predicción coincide con model(x) en un tensor dummy (assert allclose) y lanzar error si difiere — así un cambio futuro de arqu_ (S)
- 🔵 **Normalización min-max por imagen del CAM puede amplificar ruido en mapas casi planos** — `src/xai/cam.py:115-123 (_resize_normalize)` — _Detectar mapas degenerados: si (max-min) < umbral relativo, devolver mapa neutro (constante) o marcar la muestra como 'sin saliencia significativa' en el reporte, en vez de normali_ (S)
- 🔵 **tape.watch(feat) colocado después del forward; redundante y potencial fuente de confusión/error futuro** — `src/xai/cam.py:97-102` — _Eliminar el tape.watch(feat) redundante (feat ya está en el grafo del tape) o, si se quiere robustez frente a refactors, mover explícitamente la llamada y documentar la invariante._ (S)
- 🔵 **n_steps=64 en IG sin verificación de convergencia; el test de completitud usa 256 pasos, no 64** — `src/xai/run.py:198 (default 64); src/xai/integrated_gradients.py:32; tests/test_xai.py:128` — _1) Añadir un test/aserción en runtime que falle si completeness_error supera un umbral (p.ej. >1e-3) con los ig_steps reales (64), garantizando convergencia en cada ejecución. 2) D_ (S)
- 🔵 **concordance_with_ablation es direccional trivial con 2 covariables; se presenta como triangulación robusta** — `src/xai/integrated_gradients.py:119-142; docs/decisions/0006...md:35` — _Mantener la concordancia direccional pero declarar explícitamente en el paper su limitación (solo 2 grupos ⇒ acuerdo binario, sin significancia estadística). Si se desea robustez, _ (S)
- ⚪ **Quantus prometido en ADR 0014 como evaluación complementaria, no implementado** — `docs/decisions/0014...md:46-47, 60; src/xai/metrics.py:11-12` — _O bien añadir una verificación cruzada mínima con Quantus (p.ej. una métrica de robustez/fidelidad sobre 1-2 muestras) para respaldar las métricas nativas, o bien actualizar ADR 00_ (S)

### Ética/Legal

- 🟡 **Disclaimer médico ausente en las pantallas operativas de la web (solo enterrado en 'Acerca de')** — `dashboard/frontend/src/components/Configuracion.jsx:46-48; ausente en Evaluaciones.jsx, Ep` — _Mostrar el disclaimer completo (no es dispositivo médico registrado ante DIGEMID, no sustituye diagnóstico profesional, resultados orientativos) de forma persistente y visible en l_ (S)
- 🟡 **No existe plantilla de consentimiento informado/asentimiento ni constancia CEI en el repositorio** — `anemia-cnn-provenance/ (búsqueda consent*/asentimiento*/CEI*/etic* → sin resultados); over` — _Añadir al repo (docs/etica/) la plantilla de consentimiento informado del cuidador y de asentimiento del menor (cuando aplique), y la referencia/constancia del expediente CEI-UPeU _ (M)
- 🟡 **Transmisión de PII/GPS de menores sobre HTTP en claro (usesCleartextTraffic) — aceptado como 'prototipo' pero sin barrera para producción** — `android-app/app/src/main/AndroidManifest.xml:17; android-app/.../MainActivity.kt:168,222; ` — _Aunque sea prototipo, restringir cleartext a debug (usesCleartextTraffic solo en el buildType debug vía networkSecurityConfig) y rechazar URLs no-https cuando se vaya a enviar PII._ (M)
- 🟡 **Credenciales por defecto admin/admin123 expuestas en la UI de ambos clientes** — `dashboard/frontend/src/components/Login.jsx:90; android-app/.../MainActivity.kt:317-321; d` — _Eliminar la pista de credenciales de la UI de producción (mostrarla solo en build de desarrollo o en el README). Forzar cambio de contraseña en el primer login del admin sembrado y_ (S)
- 🔵 **strings.xml de Android casi vacío: textos clínicos, disclaimer y consentimiento hardcodeados en Kotlin (no localizables ni auditables)** — `android-app/app/src/main/res/values/strings.xml:1-3; android-app/.../MainActivity.kt:868,1` — _Extraer todo el copy ético/clínico (disclaimer, consentimiento, avisos Ley 29733) a strings.xml con nombres semánticos (p.ej. consent_caregiver, disclaimer_not_medical). Facilita l_ (S)
- 🔵 **Atribución CC BY 4.0 de CP-AnemiC: completa en repo/tesis pero con autores/identificadores inconsistentes entre fuentes** — `CITATION.cff:84-100; config.yaml:11-13; README.md:111-116; overleaf-tesis/referencias.bib:` — _Unificar la lista de autores y el DOI de CP-AnemiC verificándolos contra la página oficial de Mendeley/artículo, y reflejar la misma cita en CITATION.cff, config.yaml, README, tesi_ (S)

## 4. Qué falta implementar (roadmap de completitud)

### (a) Para defender / publicar la tesis
- **Resolver la validación cruzada** (decisión de fondo): implementar `StratifiedKFold(5)` real y reportar media±DE por fold, **o** corregir `config.yaml` + metodología para describir el holdout único y recalcular la potencia sobre n=102. *(L o M)* — **bloqueante para la defensa**
- **Unificar H1/H2/H3** en todo el documento y corregir la hipótesis de cuantización para que coincida con los resultados (FP16 preserva, INT8 degrada). *(S)*
- **Cerrar los TODO** del paper/tesis: prevalencia MINSA/ENDES, URL del repo y **latencia en dispositivo físico** (requiere medición real). *(S + medición)*
- **Coherencia de cifras**: DOI/autoría de CP-AnemiC, dimensiones del género (2 vs 3), "bit-exact" → "reproducibilidad por semilla". *(S)*
- **XAI sobre la imagen**: aportar atribución pixel-level axiomática y **demostrar empíricamente** la ventaja de HiResCAM sobre Grad-CAM (justificación del ADR 0005). *(M–L)*

### (b) Para que web + móvil sean producto usable y seguro
- **Auth**: secreto obligatorio, contraseña admin forzada, rate limiting/lockout, revocación de tokens (`jti`), CORS restringido. *(S–M)*
- **Privacidad**: cifrar PII en reposo (simétrico con SQLCipher de Android), anonimizar/enmascarar por defecto, **consentimiento explícito** para GPS y reducir su precisión, disclaimer médico en pantallas operativas. *(M)*
- **Reproducibilidad/CI**: modelos en LFS o documentar regeneración + SHA-256; `ARG BASE_IMAGE` en `Dockerfile`; `env_file` opcional; lockfile + `npm ci`; jobs de CI para backend/frontend/Android; umbral de cobertura; escaneo de secretos/dependencias. *(S–M)*
- **Pruebas**: paridad canónica Python↔Kotlin (vectores dorados), inferencia cuantizada on-device, RBAC negativo, regresión de bugs ya corregidos. *(M)*

### (c) Trabajo futuro declarado que conviene cerrar o reclasificar con honestidad
- **Benchmark en dispositivos físicos** (3 gamas declaradas en `config.yaml`): hoy es teórico → medir o marcar explícitamente como pendiente.
- **Estudio de usabilidad SUS n≥12**: es trabajo futuro, pero `CITATION.cff` lo presenta como realizado → corregir.
- pointing_game / MedSAM (ROI sobre conjuntiva).

## 5. Fortalezas (lo que está bien hecho)
- **Arquitectura de reproducibilidad**: `src/` ejecutable por CLI + tests, Docker con seed/PYTHONHASHSEED, partición y preprocesamiento sí deterministas, config centralizada.
- **Decisiones documentadas**: 18 ADRs con justificación — práctica de ingeniería por encima de la media de una tesis de pregrado.
- **Provenance criptográfico end-to-end**: ECDSA P-256 en Keystore, JSON canónico, cadena hash y export FHIR — un aporte genuino y poco común en la literatura de anemia conjuntival.
- **Honestidad estadística** donde sí se aplicó: McNemar/Holm, IC de Hanley–McNeil, reconocimiento explícito de la potencia limitada.
- **Antecedentes verificados** (deep-research) y **capa de visualización** recién ejecutada con outputs reales.

## 6. Plan de acción en 3 olas

**🌊 Ola 1 — rápida y segura (S, ~1 día), sin decisiones de fondo:**
JWT_SECRET obligatorio + abortar si es placeholder (C1) · contraseña admin forzada (C2) · quitar defaults `changeme` de compose · `ARG BASE_IMAGE` en Dockerfile (A7) · `env_file` opcional (A8) · lockfile + `npm ci` (A9) · reemplazar términos prohibidos en la UI (A14) · disclaimer médico en pantallas · unificar H1/H2/H3 y corregir hipótesis de cuantización (A4, A5) · "bit-exact"→"por semilla" (A13) · sincronizar README (estructura + ADRs + auth), README-frontend (A10) y CITATION.cff.

**🌊 Ola 2 — media (M), incluye 1 decisión clave:**
**Decidir CV** (implementar vs corregir afirmaciones) + ADR (C3, C5) · cifrar/anonimizar PII (A11, A15) · consentimiento + precisión GPS (A16) · rate limiting en login (A1) · job de CI para backend (A2) · test de paridad canónica (A3) · modelos en LFS o regeneración+SHA (C4) · CORS restringido · `cleartextTraffic` off en Android.

**🌊 Ola 3 — grande (L), profundidad de investigación:**
Implementar CV 5-fold real (si se eligió esa vía) · atribución pixel-level + comparativa empírica HiResCAM/Grad-CAM · benchmark en dispositivos físicos (latencia real) · estudio SUS n≥12 · tests Android/frontend · cifrado columnar de PII.

---
_Informe generado a partir de **86 agentes** (12 auditores especializados → verificación adversarial por hallazgo → síntesis). 3 hallazgos fueron **refutados** en la verificación y excluidos. El detalle completo de los 111 confirmados está en las secciones anteriores._
