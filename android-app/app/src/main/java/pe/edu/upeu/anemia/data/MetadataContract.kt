package pe.edu.upeu.anemia.data

import android.content.Context
import org.json.JSONObject

/**
 * Contrato de metadata clinica (OE5 Fase 3, ADR 0004).
 *
 * Carga `metadata_contract.json` (mismo archivo que produjo OE3) y reproduce EXACTAMENTE el
 * encoding de Python (`src/fusion/metadata.build_metadata_vector`, config A3):
 *
 *     vector A3 = [edad_zscore, genero_M, genero_F]
 *     edad_zscore = (edad_meses - age_mean) / age_std   (0.0 si la edad es desconocida)
 *     genero one-hot: M -> [1,0], F -> [0,1]
 *
 * Android DEBE usar estos `age_mean`/`age_std` exactos; recalcularlos divergiria de las
 * predicciones del modelo de fusion.
 */
data class MetadataContract(
    val ageMean: Double,
    val ageStd: Double,
    val genderCategories: List<String>,
) {
    /** Vector A3 [edad_zscore, M, F], espejo de build_metadata_vector (Python). */
    fun vectorA3(ageMonths: Float?, gender: String?): FloatArray {
        val ageZ = if (ageMonths == null || ageMonths.isNaN()) 0.0
        else (ageMonths - ageMean) / ageStd
        val g = gender?.trim()?.uppercase()
        val genderM = if (g == "M") 1.0f else 0.0f
        val genderF = if (g == "F") 1.0f else 0.0f
        return floatArrayOf(ageZ.toFloat(), genderM, genderF)
    }

    companion object {
        const val ASSET = "metadata_contract.json"

        fun load(context: Context, asset: String = ASSET): MetadataContract {
            val text = context.assets.open(asset).bufferedReader().use { it.readText() }
            val o = JSONObject(text)
            val cats = o.getJSONArray("gender_categories")
            return MetadataContract(
                ageMean = o.getDouble("age_mean"),
                ageStd = o.getDouble("age_std"),
                genderCategories = (0 until cats.length()).map { cats.getString(it) },
            )
        }
    }
}
