package pe.edu.upeu.anemia.ml

import android.graphics.Bitmap
import android.graphics.Color

/**
 * Control de calidad de imagen on-device (coherente con el QC del dataset, OE1): rechaza capturas
 * muy oscuras / sobreexpuestas / borrosas ANTES de inferir, para no producir una probabilidad basura.
 *
 * Métricas ligeras sobre una versión reducida (48x48):
 *  - luminancia media (exposición)
 *  - nitidez ~ varianza del gradiente horizontal (proxy de enfoque)
 * Umbrales heurísticos y ajustables; el objetivo es orientar al usuario, no bloquear de forma estricta.
 */
object ImageQuality {

    data class Report(val ok: Boolean, val message: String?)

    private const val SIZE = 48

    fun assess(bitmap: Bitmap): Report = runCatching {
        val small = Bitmap.createScaledBitmap(bitmap, SIZE, SIZE, true)
        val lum = DoubleArray(SIZE * SIZE)
        var sum = 0.0
        for (y in 0 until SIZE) {
            for (x in 0 until SIZE) {
                val p = small.getPixel(x, y)
                val l = 0.299 * Color.red(p) + 0.587 * Color.green(p) + 0.114 * Color.blue(p)
                lum[y * SIZE + x] = l
                sum += l
            }
        }
        val mean = sum / (SIZE * SIZE)

        // Nitidez: varianza del gradiente horizontal (imagen borrosa -> gradientes pequeños).
        var gSum = 0.0
        var gSqSum = 0.0
        var n = 0
        for (y in 0 until SIZE) {
            for (x in 1 until SIZE) {
                val d = lum[y * SIZE + x] - lum[y * SIZE + x - 1]
                gSum += d
                gSqSum += d * d
                n++
            }
        }
        val sharpness = gSqSum / n - (gSum / n) * (gSum / n)

        when {
            mean < 45 -> Report(false, "Imagen muy oscura — acércate a una ventana o enciende más luz.")
            mean > 220 -> Report(false, "Imagen sobreexpuesta — evita el reflejo o flash directo.")
            sharpness < 12 -> Report(false, "Imagen borrosa — mantén firme el teléfono y enfoca la conjuntiva.")
            else -> Report(true, null)
        }
    }.getOrElse { Report(true, null) } // si el análisis falla, no bloquear el flujo
}
