package pe.edu.upeu.anemia.net

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Almacén local de la sesión del usuario (plataforma ADR 0018).
 *
 * El JWT y los datos del usuario se guardan en EncryptedSharedPreferences (cifrados con una clave
 * maestra del Android Keystore). Tras el primer login con conexión, la sesión persiste: el tamizaje
 * funciona offline y la sincronización adjunta este token. El token expira (12 h por defecto); al
 * caducar, el sync falla y el usuario vuelve a iniciar sesión cuando haya conexión.
 */
object Auth {
    private const val PREFS = "anemia_auth_prefs"
    private const val K_TOKEN = "jwt_token"
    private const val K_USER = "jwt_username"
    private const val K_FULLNAME = "jwt_fullname"
    private const val K_ROLE = "jwt_role"

    data class Session(val username: String, val fullName: String, val role: String)

    private fun prefs(context: Context): SharedPreferences {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        return EncryptedSharedPreferences.create(
            context,
            PREFS,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
        )
    }

    fun save(context: Context, token: String, username: String, fullName: String, role: String) {
        prefs(context).edit()
            .putString(K_TOKEN, token)
            .putString(K_USER, username)
            .putString(K_FULLNAME, fullName)
            .putString(K_ROLE, role)
            .apply()
    }

    fun token(context: Context): String? = prefs(context).getString(K_TOKEN, null)

    fun session(context: Context): Session? {
        val p = prefs(context)
        if (p.getString(K_TOKEN, null) == null) return null
        return Session(
            username = p.getString(K_USER, "") ?: "",
            fullName = p.getString(K_FULLNAME, "") ?: "",
            role = p.getString(K_ROLE, "") ?: "",
        )
    }

    fun clear(context: Context) {
        prefs(context).edit().clear().apply()
    }
}
