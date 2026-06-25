# App Android — Anemia Conjuntival (OE5)

Cliente móvil: clasifica anemia desde una imagen conjuntival con CNN ligera (TFLite),
firma el resultado con ECDSA P-256 (Android Keystore) y lo sincroniza con el backend de
provenance (OE7). **No se dockeriza** (ADR 0002): se desarrolla en Android Studio nativo.

> Estado: **OE5 COMPLETO (6/6 fases)**. Pipeline end-to-end validado en dispositivo: captura →
> CNN TFLite → Z-score (contrato) → firma ECDSA Keystore → SQLCipher local → sync de cola
> offline-first → backend OE7 verifica firma + cadena. Cadena de 2 bloques (idx 0→1, `prev_hash`
> enlazado) sincronizada y `valid:true` server-side.

## Requisitos

| Herramienta | Versión |
|---|---|
| Android Studio | **Hedgehog 2023.1+** (o más nuevo) |
| JDK | **17** (lo trae Android Studio; no instales otro) |
| Android SDK Platform | **34** (compileSdk/targetSdk) |
| Dispositivo / emulador | **Android 8.0+ (API 26+)** |

Versiones fijadas en el proyecto (no las cambies salvo necesidad):

| Componente | Versión |
|---|---|
| Android Gradle Plugin (AGP) | 8.13.2 (Android Studio reciente lo subió desde 8.2.2 al abrir) |
| Gradle | 8.13 |
| Kotlin | 1.9.22 |
| Compose Compiler | 1.5.8 |
| Compose BOM | 2024.02.00 |
| minSdk / compileSdk / targetSdk | 26 / 34 / 34 |

## Abrir el proyecto

1. Android Studio → **File ▸ Open** → selecciona la carpeta **`android-app/`** (no la raíz del repo).
2. En el primer **Gradle Sync**, Android Studio:
   - descarga **Gradle 8.13** (definido en `gradle/wrapper/gradle-wrapper.properties`),
   - crea **`local.properties`** apuntando a tu SDK (no se versiona),
   - descarga AGP/Kotlin/Compose y las dependencias.
3. Espera a que el sync termine sin errores.

> **Nota sobre el Gradle wrapper**: el repo incluye `gradle-wrapper.properties` pero **no** el
> binario `gradle-wrapper.jar`. Android Studio completa el wrapper automáticamente al abrir.
> Si compilas por terminal y falta el jar, ejecútalo una vez con un Gradle del sistema:
> `gradle wrapper --gradle-version 8.13` dentro de `android-app/`.

## Compilar y ejecutar

- **Build**: `Build ▸ Make Project` (o `./gradlew assembleDebug` en terminal).
- **Run**: selecciona un emulador/dispositivo **API 26+** y pulsa **Run ▸ app** (▶).
- Debe abrir la pantalla "Anemia Conjuntival" con la lista de fases del pipeline.

## Estructura

```
android-app/
├─ settings.gradle.kts        # módulos + repos
├─ build.gradle.kts           # versiones de plugins (AGP, Kotlin)
├─ gradle.properties          # AndroidX, JVM args
├─ gradle/wrapper/…           # versión de Gradle
└─ app/
   ├─ build.gradle.kts        # deps del módulo (Compose en Fase 0)
   ├─ proguard-rules.pro
   └─ src/main/
      ├─ AndroidManifest.xml
      ├─ java/pe/edu/upeu/anemia/
      │  ├─ MainActivity.kt
      │  └─ ui/theme/          # Color, Theme, Type (Material 3)
      └─ res/                  # strings, colores, icono adaptativo
```

## Próximas fases (qué viene)

- **Fase 1 — Inferencia TFLite** ✅: `mobilenet_v3_small_rgb_fp16.tflite` (FP16, no INT8 —
  preserva el AUC según OE8) ya está en `app/src/main/assets/` (vía Git LFS). `AnemiaClassifier`
  lo carga (mmap) y corre; hay un smoke test en la pantalla (~14 ms on-device). Los contratos
  (`metadata_contract.json`, `provenance_contract.json`) se copiarán en Fase 3/4.
- **Fase 2 ✅**: captura (cámara del sistema vía ActivityResult) + photo picker (galería) →
  previsualización → clasificar. Sin permisos ni FileProvider.
- **Fase 3 ✅**: metadata clínica (edad/sexo) + Z-score con `metadata_contract.json` (espejo
  exacto de `build_metadata_vector` de Python, config A3).
- **Fase 4 ✅**: firma ECDSA P-256 (Android Keystore, TEE) + JSON canónico byte-idéntico a
  Python + bloque de provenance (verificado localmente).
- **Fase 5 ✅**: Retrofit → backend OE7 (enroll + submit). Validado: HTTP 201 `accepted:true`,
  hash recomputado idéntico, firma verificada server-side, cadena `valid:true`, FHIR R4 generado.
  Emulador → host: `http://10.0.2.2:8000`. `usesCleartextTraffic` (dev; producción usaría HTTPS).
- **Fase 6 ✅**: SQLCipher (BD local cifrada AES-256; passphrase en EncryptedSharedPreferences /
  Keystore) + cadena local append-only (`nextChainTip`) + **sync de cola offline-first** (envía
  los bloques pendientes en orden, se detiene al primer rechazo). Validado: firma N bloques sin
  red y un "Sincronizar pendientes" los sube 0,1,2… encadenados (verificado server-side).

Cada fase añade sus dependencias en `app/build.gradle.kts` (aisladas para depurar el sync).

## Troubleshooting

- **"SDK location not found"** → abre el proyecto en Android Studio (crea `local.properties`),
  o crea `android-app/local.properties` con `sdk.dir=RUTA_A_TU_Android/Sdk`.
- **Error de JDK / "Unsupported class file major version"** → usa **JDK 17**
  (`File ▸ Settings ▸ Build ▸ Gradle ▸ Gradle JDK = 17`). AGP 8.2 requiere 17.
- **Sync lento la primera vez** → normal (descarga Gradle + deps). Las siguientes usan caché.
- **AS más nuevo sugiere actualizar AGP/Gradle** → puedes aceptar; si algo falla, vuelve a las
  versiones de la tabla.
