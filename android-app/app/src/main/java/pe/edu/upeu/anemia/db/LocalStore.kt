package pe.edu.upeu.anemia.db

import android.content.ContentValues
import android.content.Context
import android.util.Base64
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.google.gson.Gson
import net.zetetic.database.sqlcipher.SQLiteDatabase
import pe.edu.upeu.anemia.provenance.Provenance
import pe.edu.upeu.anemia.provenance.ProvenanceBlock
import java.security.SecureRandom

/**
 * Almacen local cifrado offline-first (OE5 Fase 6, ADR 0010).
 *
 * SQLCipher (net.zetetic:sqlcipher-android) cifra toda la base con AES-256. La passphrase se
 * genera aleatoria una vez y se guarda en EncryptedSharedPreferences (protegida por una clave
 * maestra del Android Keystore), de modo que ni la passphrase ni los datos quedan en claro
 * (datos biometricos sensibles de menores, Ley 29733).
 *
 * Guarda los bloques firmados con estado synced (0=pendiente, 1=sincronizado) para soportar el
 * flujo offline-first: firmar sin red y sincronizar despues.
 */
object LocalStore {

    private const val DB_NAME = "provenance.db"
    private const val SECURE_PREFS = "anemia_secure_prefs"
    private const val PASS_KEY = "db_passphrase"

    @Volatile private var libLoaded = false
    @Volatile private var database: SQLiteDatabase? = null

    data class Counts(val total: Int, val pending: Int)

    /** Item de historial para la UI (datos del bloque guardado, sin exponer la cripto). */
    data class HistoryItem(
        val blockHash: String,
        val index: Int,
        val prediction: String,
        val probability: String,
        val createdAt: String,
        val synced: Boolean,
    )

    /** Punta de la cadena local: indice del siguiente bloque y hash previo (cadena append-only). */
    data class ChainTip(val nextIndex: Int, val prevHash: String)

    /** Bloque pendiente de sincronizar, con su JSON listo para POST. */
    data class PendingBlock(val blockHash: String, val json: String)

    private val gson = Gson()

    private fun passphrase(context: Context): String {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        val prefs = EncryptedSharedPreferences.create(
            context,
            SECURE_PREFS,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
        )
        prefs.getString(PASS_KEY, null)?.let { return it }
        val random = ByteArray(32).also { SecureRandom().nextBytes(it) }
        val pass = Base64.encodeToString(random, Base64.NO_WRAP)
        prefs.edit().putString(PASS_KEY, pass).apply()
        return pass
    }

    @Synchronized
    private fun db(context: Context): SQLiteDatabase {
        database?.let { return it }
        if (!libLoaded) {
            System.loadLibrary("sqlcipher")
            libLoaded = true
        }
        val file = context.getDatabasePath(DB_NAME)
        file.parentFile?.mkdirs()
        // sqlcipher-android 4.6.1: el overload con password es de 4 args
        // (File, String password, CursorFactory, DatabaseErrorHandler) — ambos null aqui.
        val db = SQLiteDatabase.openOrCreateDatabase(file, passphrase(context), null, null)
        db.execSQL(
            "CREATE TABLE IF NOT EXISTS blocks (" +
                "block_hash TEXT PRIMARY KEY, block_index INTEGER NOT NULL DEFAULT 0, " +
                "record_id TEXT, prediction TEXT, probability TEXT, created_at TEXT, " +
                "block_json TEXT, synced INTEGER NOT NULL DEFAULT 0)"
        )
        // Migraciones: aniadir columnas si la tabla venia de un build previo (ALTER falla e ignora
        // si ya existen).
        runCatching { db.execSQL("ALTER TABLE blocks ADD COLUMN block_index INTEGER NOT NULL DEFAULT 0") }
        runCatching { db.execSQL("ALTER TABLE blocks ADD COLUMN block_json TEXT") }
        database = db
        return db
    }

    fun saveBlock(context: Context, block: ProvenanceBlock) {
        val values = ContentValues().apply {
            put("block_hash", block.blockHash)
            put("block_index", block.index)
            put("block_json", gson.toJson(block.toSubmitMap()))
            put("record_id", block.record.recordId)
            put("prediction", block.record.prediction)
            put("probability", block.record.probability)
            put("created_at", block.record.timestamp)
            put("synced", 0)
        }
        db(context).insertWithOnConflict("blocks", null, values, SQLiteDatabase.CONFLICT_REPLACE)
    }

    fun markSynced(context: Context, blockHash: String) {
        db(context).execSQL("UPDATE blocks SET synced=1 WHERE block_hash=?", arrayOf(blockHash))
    }

    /** Devuelve (siguiente indice, prev_hash) segun el ultimo bloque local; (0, GENESIS) si vacia. */
    fun nextChainTip(context: Context): ChainTip =
        db(context).rawQuery(
            "SELECT block_index, block_hash FROM blocks ORDER BY block_index DESC LIMIT 1", null,
        ).use {
            if (it.moveToFirst()) ChainTip(it.getInt(0) + 1, it.getString(1))
            else ChainTip(0, Provenance.GENESIS_HASH)
        }

    /** Bloques pendientes (synced=0) con JSON guardado, en orden de indice (para flush en orden). */
    fun pendingBlocks(context: Context): List<PendingBlock> {
        val out = mutableListOf<PendingBlock>()
        db(context).rawQuery(
            "SELECT block_hash, block_json FROM blocks WHERE synced=0 AND block_json IS NOT NULL " +
                "ORDER BY block_index ASC", null,
        ).use { while (it.moveToNext()) out.add(PendingBlock(it.getString(0), it.getString(1))) }
        return out
    }

    /** Historial completo (mas reciente primero) para la pantalla de Historial (OE5 capa usuario). */
    fun history(context: Context): List<HistoryItem> {
        val out = mutableListOf<HistoryItem>()
        db(context).rawQuery(
            "SELECT block_hash, block_index, prediction, probability, created_at, synced " +
                "FROM blocks ORDER BY block_index DESC", null,
        ).use {
            while (it.moveToNext()) {
                out.add(
                    HistoryItem(
                        blockHash = it.getString(0) ?: "",
                        index = it.getInt(1),
                        prediction = it.getString(2) ?: "",
                        probability = it.getString(3) ?: "",
                        createdAt = it.getString(4) ?: "",
                        synced = it.getInt(5) == 1,
                    )
                )
            }
        }
        return out
    }

    fun counts(context: Context): Counts {
        val db = db(context)
        val total = db.rawQuery("SELECT COUNT(*) FROM blocks", null).use {
            if (it.moveToFirst()) it.getInt(0) else 0
        }
        val pending = db.rawQuery("SELECT COUNT(*) FROM blocks WHERE synced=0", null).use {
            if (it.moveToFirst()) it.getInt(0) else 0
        }
        return Counts(total, pending)
    }
}
