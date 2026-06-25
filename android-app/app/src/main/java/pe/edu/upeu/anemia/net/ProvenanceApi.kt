package pe.edu.upeu.anemia.net

import okhttp3.RequestBody
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

/**
 * API del backend de provenance (OE7) consumida por la app (OE5 Fase 5).
 * Se envia el cuerpo como RequestBody (JSON ya serializado) para controlar el formato exacto.
 * La escritura (enroll/submit) exige un JWT de rol promotor+ (ADR 0018) en el header Authorization.
 */
interface ProvenanceApi {
    /** POST /api/auth/login — credenciales -> JWT (no requiere token). */
    @POST("api/auth/login")
    suspend fun login(@Body body: RequestBody): Response<ResponseBody>

    /** POST /api/devices — enrola la clave publica del dispositivo (promotor+). */
    @POST("api/devices")
    suspend fun enroll(
        @Header("Authorization") authorization: String,
        @Body body: RequestBody,
    ): Response<ResponseBody>

    /** POST /api/provenance — envia un bloque firmado; el backend verifica + guarda (promotor+). */
    @POST("api/provenance")
    suspend fun submit(
        @Header("Authorization") authorization: String,
        @Body body: RequestBody,
    ): Response<ResponseBody>
}
