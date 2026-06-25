package pe.edu.upeu.anemia.ui.theme

import android.content.Context

/**
 * Preferencia de modo oscuro (toggle manual, espejo del dashboard web).
 * Se guarda en SharedPreferences normal (no es dato sensible). `null` = aún no elegido → la app
 * usa el modo del sistema como valor inicial.
 */
object ThemePrefs {
    private const val PREFS = "anemia_theme_prefs"
    private const val K_DARK = "dark_mode"

    private fun prefs(context: Context) =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    /** true/false si el usuario eligió; null si nunca lo tocó (usar el del sistema). */
    fun darkOrNull(context: Context): Boolean? =
        prefs(context).let { if (it.contains(K_DARK)) it.getBoolean(K_DARK, false) else null }

    fun setDark(context: Context, dark: Boolean) {
        prefs(context).edit().putBoolean(K_DARK, dark).apply()
    }
}
