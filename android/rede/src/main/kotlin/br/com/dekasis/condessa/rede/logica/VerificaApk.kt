package br.com.dekasis.condessa.rede.logica

import java.io.File
import java.security.MessageDigest

/**
 * Conferência do APK baixado (spec §7, CA-M23). Puro: o `:app` lê pacote/certificados/versionCode com
 * `getPackageArchiveInfo(GET_SIGNING_CERTIFICATES)` e passa aqui. dono: A5.1.
 */
object VerificaApk {
    enum class Resultado { OK, SHA, CERT, PACOTE, VERSAO }

    fun sha256Hex(f: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        f.inputStream().use { ent ->
            val buf = ByteArray(64 * 1024)
            while (true) {
                val n = ent.read(buf)
                if (n < 0) break
                md.update(buf, 0, n)
            }
        }
        return hex(md.digest())
    }

    /** SHA-256 em hex minúsculo (também para o DER dos certificados). */
    fun hex(b: ByteArray): String = b.joinToString("") { "%02x".format(it.toInt() and 0xff) }

    /**
     * Ordem: sha do arquivo = anunciado; pacote = instalado; conjunto de certificados = do instalado e
     * contém `cert_sha256`; `versionCode` do arquivo = anunciado. [versionCodeApk] (A5.1) tem padrão
     * para a chamada da spec §2 continuar valendo; o `Atualizador` sempre passa o lido do arquivo.
     */
    fun confere(
        v: VersaoApp,
        shaArquivo: String,
        certsApk: List<String>,
        pacoteApk: String,
        certsInstalado: List<String>,
        pacoteInstalado: String,
        versionCodeApk: Long = v.versionCode.toLong(),
    ): Resultado {
        if (norm(shaArquivo) != norm(v.sha256) || norm(v.sha256).length != 64) return Resultado.SHA
        if (pacoteApk.isEmpty() || pacoteApk != pacoteInstalado) return Resultado.PACOTE
        val apk = certsApk.map(::norm).toSet()
        if (apk.isEmpty() || apk != certsInstalado.map(::norm).toSet() || norm(v.certSha256) !in apk) {
            return Resultado.CERT
        }
        if (versionCodeApk != v.versionCode.toLong()) return Resultado.VERSAO
        return Resultado.OK
    }

    /** Aceita maiúsculas e o formato `AB:CD:…` do `apksigner`. */
    private fun norm(h: String): String = h.trim().replace(":", "").lowercase()
}
