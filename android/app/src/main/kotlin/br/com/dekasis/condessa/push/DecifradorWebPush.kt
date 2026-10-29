package br.com.dekasis.condessa.push

import java.math.BigInteger
import java.nio.ByteBuffer
import java.security.AlgorithmParameters
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.SecureRandom
import java.security.interfaces.ECPrivateKey
import java.security.interfaces.ECPublicKey
import java.security.spec.ECGenParameterSpec
import java.security.spec.ECParameterSpec
import java.security.spec.ECPoint
import java.security.spec.ECPrivateKeySpec
import java.security.spec.ECPublicKeySpec
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.KeyAgreement
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/**
 * Par P-256 + `auth` do app (spec §6). `privada` = escalar `d` (32 bytes), `publica` = ponto não
 * comprimido (65 bytes, o `p256dh`), `auth` = 16 bytes. Guardado no `Cofre` por [serializar].
 */
class ChavesPush(val privada: ByteArray, val publica: ByteArray, val auth: ByteArray) {
    val p256dh: String get() = b64(publica)
    val authB64: String get() = b64(auth)

    /** `d.p256dh.auth` em base64url (vai cifrado pelo `Cofre`, chave `push_privada`). */
    fun serializar(): String = listOf(privada, publica, auth).joinToString(".") { b64(it) }

    companion object {
        fun gerar(rng: SecureRandom = SecureRandom()): ChavesPush {
            val gerador = KeyPairGenerator.getInstance("EC").apply { initialize(ECGenParameterSpec("secp256r1"), rng) }
            val par = gerador.generateKeyPair()
            val d = (par.private as ECPrivateKey).s
            val auth = ByteArray(16).also(rng::nextBytes)
            return ChavesPush(semSinal(d, 32), CurvaP256.codificar((par.public as ECPublicKey).w), auth)
        }

        /** `null` se o texto não tiver o formato de [serializar]. */
        fun ler(texto: String?): ChavesPush? {
            val partes = texto?.split('.') ?: return null
            if (partes.size != 3) return null
            return runCatching {
                val (d, pub, auth) = partes.map { deb64(it) }
                if (d.size != 32 || pub.size != 65 || auth.size != 16) null else ChavesPush(d, pub, auth)
            }.getOrNull()
        }
    }
}

/**
 * RFC 8291 (`aes128gcm`, RFC 8188) só com `javax.crypto` (DSC10). [decifrar] devolve `null` em
 * qualquer falha (formato, ECDH, tag do GCM, padding) — nenhuma exceção sai com dado da mensagem.
 */
class DecifradorWebPush(private val chaves: ChavesPush) {

    fun decifrar(corpo: ByteArray): ByteArray? = runCatching { decifrarOuFalhar(corpo) }.getOrNull()

    private fun decifrarOuFalhar(corpo: ByteArray): ByteArray? {
        if (corpo.size < CABECALHO_MIN) return null
        val buf = ByteBuffer.wrap(corpo)
        val salt = ByteArray(16).also { buf.get(it) }
        val rs = buf.int.toLong() and 0xffffffffL
        val idlen = buf.get().toInt() and 0xff
        if (rs < 18 || idlen != 65 || buf.remaining() < idlen + TAG) return null
        val asPublica = ByteArray(idlen).also { buf.get(it) }
        val cifrado = ByteArray(buf.remaining()).also { buf.get(it) }

        val segredo = KeyAgreement.getInstance("ECDH").run {
            init(CurvaP256.privada(chaves.privada))
            doPhase(CurvaP256.publica(asPublica), true)
            generateSecret()
        }
        val prkChave = hmac(chaves.auth, segredo)
        val ikm = hmac(prkChave, INFO_WEBPUSH + chaves.publica + asPublica + 1)
        val prk = hmac(salt, ikm)
        val cek = hmac(prk, INFO_CEK + 1).copyOf(16)
        val nonceBase = hmac(prk, INFO_NONCE + 1).copyOf(12)

        val saida = java.io.ByteArrayOutputStream()
        val registros = (cifrado.size + rs - 1) / rs
        for (seq in 0 until registros) {
            val ini = (seq * rs).toInt()
            val fim = minOf(cifrado.size.toLong(), ini + rs).toInt()
            if (fim - ini <= TAG) return null
            val claro = Cipher.getInstance("AES/GCM/NoPadding").run {
                init(Cipher.DECRYPT_MODE, SecretKeySpec(cek, "AES"), GCMParameterSpec(128, nonce(nonceBase, seq.toLong())))
                doFinal(cifrado, ini, fim - ini)
            }
            var i = claro.size - 1
            while (i >= 0 && claro[i] == 0.toByte()) i--
            val ultimo = seq == registros - 1
            if (i < 0 || claro[i] != (if (ultimo) 2 else 1).toByte()) return null
            saida.write(claro, 0, i)
        }
        return saida.toByteArray()
    }

    private fun nonce(base: ByteArray, seq: Long): ByteArray = base.copyOf().also {
        for (k in 0 until 8) it[11 - k] = (it[11 - k].toInt() xor ((seq ushr (8 * k)).toInt() and 0xff)).toByte()
    }

    private companion object {
        const val TAG = 16
        const val CABECALHO_MIN = 16 + 4 + 1
        val INFO_WEBPUSH = "WebPush: info\u0000".toByteArray()
        val INFO_CEK = "Content-Encoding: aes128gcm\u0000".toByteArray()
        val INFO_NONCE = "Content-Encoding: nonce\u0000".toByteArray()

        operator fun ByteArray.plus(b: Int): ByteArray = this + byteArrayOf(b.toByte())

        fun hmac(chave: ByteArray, dados: ByteArray): ByteArray =
            Mac.getInstance("HmacSHA256").run { init(SecretKeySpec(chave, "HmacSHA256")); doFinal(dados) }
    }
}

/** P-256 em bytes crus (ponto não comprimido / escalar de 32 bytes). */
internal object CurvaP256 {
    private val params: ECParameterSpec by lazy {
        AlgorithmParameters.getInstance("EC").run {
            init(ECGenParameterSpec("secp256r1"))
            getParameterSpec(ECParameterSpec::class.java)
        }
    }

    fun privada(d: ByteArray): ECPrivateKey =
        KeyFactory.getInstance("EC").generatePrivate(ECPrivateKeySpec(BigInteger(1, d), params)) as ECPrivateKey

    fun publica(ponto: ByteArray): ECPublicKey {
        require(ponto.size == 65 && ponto[0] == 4.toByte())
        val x = BigInteger(1, ponto.copyOfRange(1, 33))
        val y = BigInteger(1, ponto.copyOfRange(33, 65))
        return KeyFactory.getInstance("EC").generatePublic(ECPublicKeySpec(ECPoint(x, y), params)) as ECPublicKey
    }

    fun codificar(w: ECPoint): ByteArray = byteArrayOf(4) + semSinal(w.affineX, 32) + semSinal(w.affineY, 32)
}

internal fun semSinal(n: BigInteger, tamanho: Int): ByteArray {
    val b = n.toByteArray()
    return when {
        b.size == tamanho -> b
        b.size > tamanho -> b.copyOfRange(b.size - tamanho, b.size)
        else -> ByteArray(tamanho - b.size) + b
    }
}

internal fun b64(b: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(b)

internal fun deb64(s: String): ByteArray = Base64.getUrlDecoder().decode(s.trimEnd('='))
