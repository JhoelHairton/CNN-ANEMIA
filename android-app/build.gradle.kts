// Build script raiz. Versiones fijadas para Android Studio Hedgehog 2023.1+ (ADR 0002).
// AGP 8.13.2 + Gradle 8.13 + Kotlin 1.9.22 + Compose Compiler 1.5.8 (Android Studio reciente
// actualizo AGP/Gradle al abrir; compila y corre OK). Kotlin sigue en 1.9.22 (Compose Compiler 1.5.8).
plugins {
    id("com.android.application") version "8.13.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.22" apply false
}
