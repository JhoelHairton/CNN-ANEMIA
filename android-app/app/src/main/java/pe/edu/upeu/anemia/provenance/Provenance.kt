package pe.edu.upeu.anemia.provenance

import android.content.Context
import android.graphics.Bitmap
import java.io.ByteArrayOutputStream
import java.security.PrivateKey
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.UUID

/**
 * Registro de provenance — espejo EXACTO de ProvenanceRecord (Python): 8 campos string.
 * (La edad/sexo NO van aqui: el contrato del backend tiene estos 8 campos; extenderlo es
 * trabajo futuro que requeriria cambiar ambos lados.)
 */
data class ProvenanceRecord(
    val recordId: String,
    val deviceId: String,
    val timestamp: String,
    val imageSha256: String,
    val modelId: String,
    val modelSha256: String,
    val prediction: String,
    val probability: String,
) {
    fun toMap(): Map<String, String> = mapOf(
        "record_id" to recordId,
        "device_id" to deviceId,
        "timestamp" to timestamp,
        "image_sha256" to imageSha256,
        "model_id" to modelId,
        "model_sha256" to modelSha256,
        "prediction" to prediction,
        "probability" to probability,
    )
}

/** Bloque firmado — espejo de ProvenanceBlock (Python). */
data class ProvenanceBlock(
    val index: Int,
    val prevHash: String,
    val record: ProvenanceRecord,
    val signature: String,
    val blockHash: String,
    // Metadata opcional (NO entra en el mensaje firmado): ubicación + código de caso anónimo.
    val lat: Double? = null,
    val lng: Double? = null,
    val caseCode: String? = null,
    val dni: String? = null,
    val patientName: String? = null,
) {
    /** Cuerpo JSON para POST /api/provenance (mismas claves que BlockSubmit del backend). */
    fun toSubmitMap(): Map<String, Any> = buildMap {
        put("index", index)
        put("prev_hash", prevHash)
        put("record", record.toMap())
        put("signature", signature)
        put("block_hash", blockHash)
        lat?.let { put("lat", it) }
        lng?.let { put("lng", it) }
        caseCode?.takeIf { it.isNotBlank() }?.let { put("case_code", it) }
        dni?.takeIf { it.isNotBlank() }?.let { put("dni", it) }
        patientName?.takeIf { it.isNotBlank() }?.let { put("patient_name", it) }
    }
}

object Provenance {
    const val GENESIS_HASH = "0000000000000000000000000000000000000000000000000000000000000000"
    const val MODEL_ID = "mobilenet_v3_small_rgb_fp16"

    /** Mensaje canonico que se firma/hashea (= Python block_message). */
    fun blockMessage(index: Int, prevHash: String, record: ProvenanceRecord): ByteArray =
        Canonical.bytes(mapOf("index" to index, "prev_hash" to prevHash, "record" to record.toMap()))

    fun buildBlock(
        index: Int,
        prevHash: String,
        record: ProvenanceRecord,
        privateKey: PrivateKey,
        lat: Double? = null,
        lng: Double? = null,
        caseCode: String? = null,
        dni: String? = null,
        patientName: String? = null,
    ): ProvenanceBlock {
        val msg = blockMessage(index, prevHash, record) // metadata (GPS/caso/PII) NO va en el mensaje firmado
        return ProvenanceBlock(
            index = index,
            prevHash = prevHash,
            record = record,
            signature = KeystoreSigner.signHex(privateKey, msg),
            blockHash = Hashing.sha256Hex(msg),
            lat = lat,
            lng = lng,
            caseCode = caseCode,
            dni = dni,
            patientName = patientName,
        )
    }

    /** Timestamp UTC ISO-8601 (= Python utc_now_iso, "yyyy-MM-dd'T'HH:mm:ss'Z'"). */
    fun utcNowIso(): String =
        SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US)
            .apply { timeZone = TimeZone.getTimeZone("UTC") }
            .format(Date())

    fun newRecordId(): String = UUID.randomUUID().toString()

    /** device_id estable por instalacion (persistido). */
    fun deviceId(context: Context): String {
        val prefs = context.getSharedPreferences("anemia_prefs", Context.MODE_PRIVATE)
        prefs.getString("device_id", null)?.let { return it }
        val id = "android-" + UUID.randomUUID().toString()
        prefs.edit().putString("device_id", id).apply()
        return id
    }

    fun modelSha256(context: Context, asset: String): String =
        context.assets.open(asset).use { Hashing.sha256Hex(it.readBytes()) }

    /** Probabilidad como string de 6 decimales (= Python format_float, Locale.US para el punto). */
    fun probabilityString(p: Float): String = String.format(Locale.US, "%.6f", p)

    /**
     * SHA-256 hex de los bytes ORIGINALES de la imagen (el JPEG/PNG tal como entro de galeria o
     * camara), ANTES de cualquier decode/downsample. Espejo EXACTO de Python `sha256_file`
     * (canonical.py): cliente y servidor hashean los mismos bytes de origen, de modo que
     * `image_sha256` es reproducible y comparable (garantia de provenance sobre la imagen real).
     */
    fun imageSha256(bytes: ByteArray): String = Hashing.sha256Hex(bytes)

    /**
     * OBSOLETO — NO reproducible. Re-encodea a PNG un Bitmap que ya paso por downsampling/thumbnail,
     * por lo que el hash no corresponde a ningun archivo real y NO es byte-identico a `sha256_file`
     * de Python (los encoders PNG difieren entre plataformas). Rompe la garantia de provenance sobre
     * la imagen. Usa `imageSha256(bytes)` con los bytes originales del archivo de origen.
     */
    @Deprecated(
        "Hashea un PNG re-encodeado de un Bitmap ya transformado; no corresponde a la imagen real " +
            "ni coincide con sha256_file de Python. Usa imageSha256(bytes: ByteArray).",
        ReplaceWith("imageSha256(bytes)"),
    )
    fun imageSha256(bitmap: Bitmap): String {
        val out = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)
        return Hashing.sha256Hex(out.toByteArray())
    }
}
