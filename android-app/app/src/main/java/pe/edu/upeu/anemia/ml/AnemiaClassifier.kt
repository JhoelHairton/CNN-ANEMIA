package pe.edu.upeu.anemia.ml

import android.content.Context
import android.graphics.Bitmap
import android.os.SystemClock
import org.tensorflow.lite.Interpreter
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel

/**
 * Clasificador de anemia on-device con TFLite (OE5 Fase 1).
 *
 * Modelo: MobileNetV3-small **FP16** (OE8 recomendo FP16: preserva el AUC; INT8 lo degrada).
 * El modelo lleva preprocesamiento interno (ADR 0012), por lo que se le entrega la imagen RGB
 * en crudo [0,255] como float32 (NHWC 1x224x224x3). Salida: sigmoide [1,1] = P(anemia).
 *
 * El .tflite vive en assets/ y se mapea en memoria (requiere noCompress 'tflite' en Gradle).
 */
class AnemiaClassifier(
    context: Context,
    modelAsset: String = MODEL_ASSET,
    numThreads: Int = 4,
) : AutoCloseable {

    private val interpreter: Interpreter =
        Interpreter(loadModel(context, modelAsset), Interpreter.Options().apply {
            setNumThreads(numThreads)
        })

    /** Resultado de una inferencia. */
    data class Result(val probability: Float, val isAnemic: Boolean, val latencyMs: Long)

    /** Clasifica un Bitmap (se redimensiona a 224x224). */
    fun classify(bitmap: Bitmap): Result {
        val resized =
            if (bitmap.width == INPUT_SIZE && bitmap.height == INPUT_SIZE) bitmap
            else Bitmap.createScaledBitmap(bitmap, INPUT_SIZE, INPUT_SIZE, true)

        val input = toInputBuffer(resized)
        val output = Array(1) { FloatArray(1) }

        val start = SystemClock.elapsedRealtime()
        interpreter.run(input, output)
        val latency = SystemClock.elapsedRealtime() - start

        val p = output[0][0]
        return Result(probability = p, isAnemic = p >= 0.5f, latencyMs = latency)
    }

    /** Convierte la imagen a ByteBuffer float32 RGB [0,255] (sin normalizar; lo hace el modelo). */
    private fun toInputBuffer(bmp: Bitmap): ByteBuffer {
        val buffer = ByteBuffer
            .allocateDirect(4 * INPUT_SIZE * INPUT_SIZE * CHANNELS)
            .order(ByteOrder.nativeOrder())
        val pixels = IntArray(INPUT_SIZE * INPUT_SIZE)
        bmp.getPixels(pixels, 0, INPUT_SIZE, 0, 0, INPUT_SIZE, INPUT_SIZE)
        for (px in pixels) {
            buffer.putFloat(((px shr 16) and 0xFF).toFloat()) // R
            buffer.putFloat(((px shr 8) and 0xFF).toFloat())  // G
            buffer.putFloat((px and 0xFF).toFloat())          // B
        }
        buffer.rewind()
        return buffer
    }

    override fun close() = interpreter.close()

    companion object {
        const val MODEL_ASSET = "mobilenet_v3_small_rgb_fp16.tflite"
        const val INPUT_SIZE = 224
        const val CHANNELS = 3

        private fun loadModel(context: Context, asset: String): MappedByteBuffer {
            context.assets.openFd(asset).use { fd ->
                FileInputStream(fd.fileDescriptor).use { fis ->
                    return fis.channel.map(
                        FileChannel.MapMode.READ_ONLY,
                        fd.startOffset,
                        fd.declaredLength,
                    )
                }
            }
        }
    }
}
