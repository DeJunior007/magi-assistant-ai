package br.com.dekasis.condessa.rede.android

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.io.File
import java.security.KeyStore
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import br.com.dekasis.condessa.rede.logica.JsonAyanami

/** AES-256-GCM no AndroidKeyStore, `noBackupFilesDir/cofre.bin` (spec §8.1). dono: A1.1. */
interface Cofre {
    fun ler(chave: String): String?
    fun gravar(chave: String, valor: String)
    fun apagar()

    companion object {
        const val TOKEN = "token"
        const val BASE = "base"
        const val PUSH_PRIVADA = "push_privada"
        const val ALIAS = "condessa-cofre"

        /** O cofre de verdade: chave não exportável no `AndroidKeyStore`. */
        fun doAparelho(context: Context): Cofre =
            CofreArquivo(File(context.noBackupFilesDir, "cofre.bin")) { chaveKeystore() }

        private fun chaveKeystore(): SecretKey {
            val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
            val gerador = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
            gerador.init(
                KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256)
                    .setRandomizedEncryptionRequired(true)
                    .build(),
            )
            return gerador.generateKey()
        }
    }
}

/**
 * Arquivo JSON `{chave: base64(iv‖ct)}`; cada item cifrado com AES-GCM (IV de 12 bytes novo a cada
 * gravação, tag de 128 bits). A chave vem de fora (Keystore no aparelho, chave JVM nos testes).
 */
class CofreArquivo(private val arquivo: File, private val chave: () -> SecretKey) : Cofre {

    @Synchronized
    override fun ler(chave: String): String? {
        val b64 = itens()[chave]?.jsonPrimitive?.content ?: return null
        return runCatching { abrir(Base64.getDecoder().decode(b64)) }.getOrNull()
    }

    @Synchronized
    override fun gravar(chave: String, valor: String) {
        val novo = itens().toMutableMap()
        novo[chave] = JsonPrimitive(Base64.getEncoder().encodeToString(fechar(valor)))
        arquivo.parentFile?.mkdirs()
        val tmp = File(arquivo.path + ".tmp")
        tmp.writeText(JsonObject(novo).toString())
        if (!tmp.renameTo(arquivo)) {
            arquivo.writeText(tmp.readText())
            tmp.delete()
        }
    }

    @Synchronized
    override fun apagar() {
        arquivo.delete()
    }

    private fun itens(): Map<String, kotlinx.serialization.json.JsonElement> =
        if (!arquivo.exists()) {
            emptyMap()
        } else {
            runCatching { JsonAyanami.parseToJsonElement(arquivo.readText()).jsonObject }.getOrDefault(JsonObject(emptyMap()))
        }

    private fun fechar(valor: String): ByteArray {
        val c = Cipher.getInstance(TRANSFORMACAO)
        c.init(Cipher.ENCRYPT_MODE, chave())
        val ct = c.doFinal(valor.toByteArray(Charsets.UTF_8))
        return c.iv + ct
    }

    private fun abrir(dados: ByteArray): String {
        val c = Cipher.getInstance(TRANSFORMACAO)
        c.init(Cipher.DECRYPT_MODE, chave(), GCMParameterSpec(128, dados, 0, IV))
        return String(c.doFinal(dados, IV, dados.size - IV), Charsets.UTF_8)
    }

    private companion object {
        const val TRANSFORMACAO = "AES/GCM/NoPadding"
        const val IV = 12
    }
}
