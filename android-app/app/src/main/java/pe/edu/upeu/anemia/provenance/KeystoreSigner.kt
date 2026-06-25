package pe.edu.upeu.anemia.provenance

import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyInfo
import android.security.keystore.KeyProperties
import android.security.keystore.StrongBoxUnavailableException
import android.util.Base64
import android.util.Log
import java.security.KeyFactory
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.PublicKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

/**
 * Firma ECDSA P-256 con Android Keystore (OE6, ADR 0004).
 *
 * La clave privada se genera en el TEE (hardware-backed, NO extraible). Se firma con
 * "SHA256withECDSA" -> firma DER (ASN.1), exactamente el formato que el backend Python verifica
 * (cryptography usa el mismo). La clave publica se exporta como X.509 SubjectPublicKeyInfo (PEM)
 * para enrolarla en el servidor (POST /api/devices).
 *
 * Respaldo en hardware (TEE/StrongBox) — cierra el hallazgo de auditoria:
 *   1) Al generar la clave se solicita StrongBox (setIsStrongBoxBacked) cuando el SO lo soporta
 *      (API 28+). Si el dispositivo NO tiene StrongBox se captura StrongBoxUnavailableException y
 *      se reintenta SIN StrongBox (la clave sigue protegida por el TEE estandar); se degrada con
 *      aviso, sin romper dispositivos sin StrongBox.
 *   2) Tras obtener la clave se consulta KeyInfo para conocer y registrar el nivel REAL de
 *      proteccion (isInsideSecureHardware / getSecurityLevel en API 31+). `securityLevel()` y
 *      `requireHardwareBacked()` exponen esa garantia a quien la necesite verificar.
 */
object KeystoreSigner {
    const val ALIAS = "anemia_provenance_key"
    private const val KEYSTORE = "AndroidKeyStore"
    private const val ALGO = "SHA256withECDSA"
    private const val TAG = "KeystoreSigner"

    /** Nivel de respaldo de la clave de firma (de mas a menos fuerte). */
    enum class SecurityLevel { STRONGBOX, TEE, SOFTWARE, UNKNOWN }

    fun getOrCreateKeyPair(): KeyPair {
        val ks = KeyStore.getInstance(KEYSTORE).apply { load(null) }
        (ks.getEntry(ALIAS, null) as? KeyStore.PrivateKeyEntry)?.let {
            val kp = KeyPair(it.certificate.publicKey, it.privateKey)
            logSecurityLevel(kp.private)
            return kp
        }
        // Intento 1: con StrongBox (chip de seguridad dedicado) si el SO lo soporta.
        val kp = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            try {
                generateKeyPair(strongBox = true)
            } catch (e: StrongBoxUnavailableException) {
                Log.w(TAG, "StrongBox no disponible; se genera la clave en el TEE estandar.", e)
                generateKeyPair(strongBox = false)
            }
        } else {
            generateKeyPair(strongBox = false)
        }
        logSecurityLevel(kp.private)
        return kp
    }

    private fun generateKeyPair(strongBox: Boolean): KeyPair {
        val kpg = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, KEYSTORE)
        val spec = KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_SIGN)
            .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
            .setDigests(KeyProperties.DIGEST_SHA256)
            .apply {
                if (strongBox && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    setIsStrongBoxBacked(true)
                }
            }
            .build()
        kpg.initialize(spec)
        return kpg.generateKeyPair()
    }

    /**
     * Nivel REAL de proteccion de la clave privada segun el Keystore.
     * En API 31+ usa KeyInfo.getSecurityLevel(); en 23..30 usa isInsideSecureHardware()
     * (no distingue StrongBox de TEE, por lo que devuelve TEE como minimo hardware-backed).
     */
    @Suppress("DEPRECATION") // isInsideSecureHardware: necesario en API 23..30 (pre getSecurityLevel)
    fun securityLevel(privateKey: PrivateKey): SecurityLevel {
        val keyInfo = try {
            KeyFactory.getInstance(privateKey.algorithm, KEYSTORE)
                .getKeySpec(privateKey, KeyInfo::class.java)
        } catch (e: Exception) {
            Log.w(TAG, "No se pudo obtener KeyInfo de la clave de firma.", e)
            return SecurityLevel.UNKNOWN
        }
        return when {
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> when (keyInfo.securityLevel) {
                KeyProperties.SECURITY_LEVEL_STRONGBOX -> SecurityLevel.STRONGBOX
                KeyProperties.SECURITY_LEVEL_TRUSTED_ENVIRONMENT -> SecurityLevel.TEE
                KeyProperties.SECURITY_LEVEL_SOFTWARE,
                KeyProperties.SECURITY_LEVEL_UNKNOWN_SECURE -> SecurityLevel.SOFTWARE
                else -> SecurityLevel.UNKNOWN
            }
            keyInfo.isInsideSecureHardware -> SecurityLevel.TEE
            else -> SecurityLevel.SOFTWARE
        }
    }

    /** True si la clave de firma reside en hardware seguro (TEE o StrongBox), no en software. */
    fun isHardwareBacked(privateKey: PrivateKey): Boolean =
        securityLevel(privateKey).let { it == SecurityLevel.TEE || it == SecurityLevel.STRONGBOX }

    /**
     * Exige respaldo en hardware: lanza IllegalStateException si la clave NO esta en TEE/StrongBox.
     * Opcional para flujos que quieran rechazar la firma en dispositivos sin hardware seguro
     * (la garantia 'clave no extraible' solo se cumple con respaldo en hardware).
     */
    fun requireHardwareBacked(privateKey: PrivateKey) {
        check(isHardwareBacked(privateKey)) {
            "La clave de provenance NO esta respaldada en hardware (TEE/StrongBox): " +
                "nivel=${securityLevel(privateKey)}. No se garantiza que sea no extraible."
        }
    }

    private fun logSecurityLevel(privateKey: PrivateKey) {
        val level = securityLevel(privateKey)
        if (level == SecurityLevel.SOFTWARE || level == SecurityLevel.UNKNOWN) {
            Log.w(TAG, "Clave de provenance con respaldo $level (NO hardware-backed).")
        } else {
            Log.i(TAG, "Clave de provenance respaldada en hardware: $level.")
        }
    }

    /** Clave publica en PEM X.509 (lo que se envia al enrolarse). */
    fun publicKeyPem(publicKey: PublicKey): String {
        val b64 = Base64.encodeToString(publicKey.encoded, Base64.NO_WRAP)
        return "-----BEGIN PUBLIC KEY-----\n" +
            b64.chunked(64).joinToString("\n") +
            "\n-----END PUBLIC KEY-----\n"
    }

    fun sign(privateKey: PrivateKey, data: ByteArray): ByteArray =
        Signature.getInstance(ALGO).run {
            initSign(privateKey)
            update(data)
            sign()
        }

    fun signHex(privateKey: PrivateKey, data: ByteArray): String = sign(privateKey, data).toHex()

    /** Verificacion local (mismo dispositivo) para confirmar firma antes de enviar. */
    fun verifyHex(publicKey: PublicKey, signatureHex: String, data: ByteArray): Boolean =
        runCatching {
            Signature.getInstance(ALGO).run {
                initVerify(publicKey)
                update(data)
                verify(hexToBytes(signatureHex))
            }
        }.getOrDefault(false)

    private fun hexToBytes(hex: String): ByteArray =
        ByteArray(hex.length / 2) {
            ((hex[it * 2].digitToInt(16) shl 4) + hex[it * 2 + 1].digitToInt(16)).toByte()
        }
}
