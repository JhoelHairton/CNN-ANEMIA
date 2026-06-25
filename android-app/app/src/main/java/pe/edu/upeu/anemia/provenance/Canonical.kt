package pe.edu.upeu.anemia.provenance

import java.security.MessageDigest

/**
 * Serializacion canonica determinista (OE6, ADR 0003/0004) — espejo EXACTO de Python
 * (`src/provenance/canonical.canonical_bytes`):
 *
 *     json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
 *
 * Reglas: claves ordenadas lexicograficamente, sin espacios, UTF-8, sin floats (la probabilidad
 * va como string de 6 decimales). El escaping de strings replica el de json.dumps de Python
 * (\" \\ \n \r \t \b \f y \uXXXX para control < 0x20; resto literal por ensure_ascii=False).
 *
 * Contrato de ordenamiento (paridad con Python sort_keys): Python ordena por CODE-POINT
 * Unicode, no por unidad de codigo UTF-16. Para chars fuera del BMP (pares subrogados) el
 * `String.compareTo` de Kotlin/Java diverge de Python. Por eso aqui se ordena por la
 * secuencia de code-points (`compareByCodePoints`). Ademas, por invariante del contrato TODAS
 * las claves del payload firmado son ASCII (record_id, device_id, ..., index, prev_hash, record);
 * se valida defensivamente con `requireAsciiKey` para que cualquier clave futura no-ASCII falle
 * de inmediato en vez de producir bytes distintos al servidor Python.
 */
object Canonical {

    private val BACKSPACE = 8.toChar()
    private val FORMFEED = 12.toChar()

    fun bytes(obj: Any?): ByteArray = json(obj).toByteArray(Charsets.UTF_8)

    fun json(obj: Any?): String = when (obj) {
        null -> "null"
        is String -> quote(obj)
        is Boolean -> obj.toString()
        is Int -> obj.toString()
        is Long -> obj.toString()
        is Map<*, *> -> buildString {
            append("{")
            obj.entries
                .map { (it.key as String) to it.value }
                .sortedWith(compareByCodePoints { it.first })
                .forEachIndexed { i, (key, value) ->
                    if (i > 0) append(",")
                    requireAsciiKey(key)
                    append(quote(key)).append(":").append(json(value))
                }
            append("}")
        }
        is List<*> -> buildString {
            append("[")
            obj.forEachIndexed { i, v -> if (i > 0) append(","); append(json(v)) }
            append("]")
        }
        else -> throw IllegalArgumentException("Tipo no soportado en canonical: ${obj::class}")
    }

    /**
     * Comparador por secuencia de code-points Unicode (igual que el orden de Python `sort_keys`),
     * a diferencia de `String.compareTo` que compara unidades UTF-16 y diverge para pares subrogados.
     */
    private fun <T> compareByCodePoints(selector: (T) -> String): Comparator<T> =
        Comparator { a, b ->
            val sa = selector(a)
            val sb = selector(b)
            var i = 0
            var j = 0
            while (i < sa.length && j < sb.length) {
                val cpA = sa.codePointAt(i)
                val cpB = sb.codePointAt(j)
                if (cpA != cpB) return@Comparator cpA.compareTo(cpB)
                i += Character.charCount(cpA)
                j += Character.charCount(cpB)
            }
            (sa.length - i).compareTo(sb.length - j)
        }

    /** Invariante del contrato: las claves del payload firmado deben ser ASCII (paridad determinista). */
    private fun requireAsciiKey(key: String) {
        for (c in key) {
            if (c.code > 0x7f) {
                throw IllegalArgumentException(
                    "Clave no-ASCII en payload canonico: '$key'. El contrato exige claves ASCII " +
                        "para garantizar bytes identicos entre Kotlin y Python."
                )
            }
        }
    }

    private fun quote(s: String): String = buildString {
        append('"')
        for (c in s) {
            when (c) {
                '"' -> append("\\\"")
                '\\' -> append("\\\\")
                '\n' -> append("\\n")
                '\r' -> append("\\r")
                '\t' -> append("\\t")
                BACKSPACE -> append("\\b")
                FORMFEED -> append("\\f")
                else -> if (c.code < 0x20) append("\\u%04x".format(c.code)) else append(c)
            }
        }
        append('"')
    }
}

/** Hashing SHA-256 (hex en minusculas, igual que `.hex()` de Python). */
object Hashing {
    fun sha256Hex(data: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(data).toHex()
}

fun ByteArray.toHex(): String = joinToString("") { "%02x".format(it) }
