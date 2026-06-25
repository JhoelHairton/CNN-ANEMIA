package pe.edu.upeu.anemia.net

import pe.edu.upeu.anemia.BuildConfig
import com.google.gson.Gson
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

/**
 * Cliente del backend de provenance (OE5 Fase 5/6 + plataforma ADR 0018).
 *
 * login() autentica al usuario (personal de salud) y devuelve un JWT. syncPending implementa el
 * flujo offline-first: enrola el dispositivo y envia TODOS los bloques pendientes EN ORDEN de indice,
 * con el JWT en el header Authorization (el backend exige rol promotor+ para escribir). Se detiene al
 * primer rechazo porque la cadena es append-only.
 *
 * Emulador -> host: http://10.0.2.2:8000. Dispositivo fisico: la IP LAN del PC.
 */
object BackendClient {
    private val gson = Gson()
    private val JSON = "application/json".toMediaType()

    /** Resumen de un sync de cola: hashes aceptados (para marcarlos synced) + mensaje legible. */
    data class SyncSummary(val accepted: List<String>, val message: String)

    /** Resultado del login: token JWT + datos del usuario autenticado. */
    data class LoginResult(val token: String, val username: String, val fullName: String, val role: String)

    private fun api(baseUrl: String): ProvenanceApi {
        val url = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        // Logging SOLO en debug: en BASIC el header Authorization (Bearer <jwt>) aparecería en
        // Logcat. En release se desactiva para no filtrar el token (auditoría de seguridad).
        val logging = HttpLoggingInterceptor().apply {
            level = if (BuildConfig.DEBUG) HttpLoggingInterceptor.Level.BASIC else HttpLoggingInterceptor.Level.NONE
        }
        val client = OkHttpClient.Builder()
            .addInterceptor(logging)
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .build()
        return Retrofit.Builder()
            .baseUrl(url)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ProvenanceApi::class.java)
    }

    /** Autentica contra POST /api/auth/login. Lanza excepcion si las credenciales son invalidas. */
    suspend fun login(baseUrl: String, username: String, password: String): LoginResult {
        val api = api(baseUrl)
        val body = gson.toJson(mapOf("username" to username, "password" to password)).toRequestBody(JSON)
        val resp = api.login(body)
        if (!resp.isSuccessful) throw RuntimeException("login_${resp.code()}")
        val json = resp.body()?.string() ?: throw RuntimeException("login_empty")
        @Suppress("UNCHECKED_CAST")
        val m = gson.fromJson(json, Map::class.java) as Map<String, Any?>
        val token = m["access_token"] as? String ?: throw RuntimeException("login_no_token")
        return LoginResult(
            token = token,
            username = m["username"] as? String ?: username,
            fullName = m["full_name"] as? String ?: "",
            role = m["role"] as? String ?: "promotor",
        )
    }

    /**
     * Enrola el device y envia los bloques pendientes EN ORDEN, con el JWT en Authorization.
     *
     * @param pending lista de (block_hash, json_body) ordenada por indice ascendente.
     * @param token JWT del usuario autenticado (rol promotor+).
     */
    suspend fun syncPending(
        baseUrl: String,
        deviceId: String,
        publicKeyPem: String,
        pending: List<Pair<String, String>>,
        token: String,
    ): SyncSummary {
        val api = api(baseUrl)
        val auth = "Bearer $token"

        val enroll = api.enroll(
            auth,
            gson.toJson(mapOf("device_id" to deviceId, "public_key_pem" to publicKeyPem)).toRequestBody(JSON),
        )

        val accepted = mutableListOf<String>()
        val sb = StringBuilder("enroll HTTP ${enroll.code()}")
        for ((hash, json) in pending) {
            val resp = api.submit(auth, json.toRequestBody(JSON))
            if (resp.code() == 201) {
                accepted.add(hash)
                sb.append(" | 201")
            } else {
                val err = (resp.errorBody()?.string() ?: "").take(60)
                sb.append(" | ${resp.code()} $err")
                break // cadena append-only: si uno falla, los siguientes tambien
            }
        }
        sb.append("  (${accepted.size}/${pending.size} ok)")
        return SyncSummary(accepted, sb.toString())
    }
}
