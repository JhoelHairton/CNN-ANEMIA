# Diagramas UML del Proyecto

Archivos Mermaid (.mmd) listos para renderizar en:
- **Obsidian** (con plugin Mermaid)
- **GitHub** (renderizan automáticamente en markdown)
- **mermaid-cli** (`mmdc`) para exportar a PNG/SVG
- **mermaid.live** (web viewer)

## Lista de diagramas

| # | Archivo | Tipo | Qué muestra |
|---|---|---|---|
| 1 | `01-componentes.mmd` | Componentes | Arquitectura general: plano dockerizado vs nativo Android |
| 2 | `02-despliegue.mmd` | Despliegue | Dónde se ejecuta cada nodo (laptop, smartphone, navegador) |
| 3 | `03-secuencia-prediccion.mmd` | Secuencia | Flujo predicción + firma ECDSA + PDF |
| 4 | `04-secuencia-verificacion.mmd` | Secuencia | Sync diferido + verificación servidor |
| 5 | `05-clases-provenance.mmd` | Clases | Módulo Provenance en Kotlin |
| 6 | `06-casos-uso.mmd` | Casos de uso | 4 actores: técnico, médico, admin, revisor |
| 7 | `07-actividad-flujo.mmd` | Actividad | Flujo end-to-end con decisiones |
| 8 | `08-estados-bloque.mmd` | Estados | Lifecycle de un ProvenanceBlock |

## Mapeo a OEs

| Diagrama | OEs implicados |
|---|---|
| 1 Componentes | OE0 (Docker) + OE2-OE7 (todos los servicios) |
| 2 Despliegue | OE0 (Docker) + OE5 (Android) + OE7 (Dashboard) |
| 3 Secuencia predicción | OE2 + OE4 + OE5 + OE6 |
| 4 Secuencia verificación | OE6 + OE7 |
| 5 Clases Provenance | OE6 |
| 6 Casos de uso | OE5 + OE7 + OE8 |
| 7 Actividad | Todo el sistema |
| 8 Estados Provenance | OE6 |

## Renderizado a imágenes

### Con mermaid-cli (recomendado)

```bash
# Instalar (una vez)
npm install -g @mermaid-js/mermaid-cli

# Renderizar uno
mmdc -i 01-componentes.mmd -o 01-componentes.png -w 1600 -H 1200

# Renderizar todos
for f in *.mmd; do
  mmdc -i "$f" -o "${f%.mmd}.png" -w 1600 -H 1200
done
```

### En Obsidian

Activar plugin **Mermaid** desde Configuración → Plugins de comunidad. Los archivos `.mmd` se renderizan al abrirlos. Para embebido en una nota, usar bloque de código con lenguaje `mermaid`.

### En GitHub README

```markdown
```mermaid
graph TB
    A --> B
```
```

GitHub los renderiza automáticamente en cualquier `.md`.

## Versionado

Estos archivos `.mmd` son código fuente versionado en Git. Los PNGs generados son artefactos y NO deben commitearse (ya están en `.gitignore`).

## Convenciones

- UML 2.5 con extensiones Mermaid.
- Nombres de actores en mayúscula y rol clínico/técnico.
- Stereotypes: `<<service>>`, `<<entity>>`, `<<actor>>` usados cuando aplica.
- Notación de notas con `note over X: texto` para clarificaciones.
- Componentes Docker prefijados con servicio (`anemia-ml`, `anemia-backend`, `anemia-db`).
