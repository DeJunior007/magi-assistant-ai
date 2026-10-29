package br.com.dekasis.condessa.update

import android.content.Context
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.content.pm.Signature
import br.com.dekasis.condessa.rede.android.InfoApk
import br.com.dekasis.condessa.rede.android.PlataformaApk
import br.com.dekasis.condessa.rede.logica.VerificaApk
import java.io.File
import java.security.MessageDigest

/** `PackageManager` atrás da [PlataformaApk] (spec §7: `GET_SIGNING_CERTIFICATES`). dono: A5.1. */
class PlataformaPm(private val context: Context) : PlataformaApk {
    private val pm: PackageManager get() = context.packageManager

    override fun instalado(): InfoApk =
        info(pm.getPackageInfo(context.packageName, PackageManager.GET_SIGNING_CERTIFICATES))
            ?: InfoApk(context.packageName, 0, emptyList())

    @Suppress("DEPRECATION")
    override fun lerArquivo(apk: File): InfoApk? {
        val p = pm.getPackageArchiveInfo(apk.path, PackageManager.GET_SIGNING_CERTIFICATES) ?: return null
        if (p.signingInfo == null) {
            // Alguns Android antigos não preenchem `signingInfo` de arquivo: cai no GET_SIGNATURES.
            pm.getPackageArchiveInfo(apk.path, PackageManager.GET_SIGNATURES)?.let { return info(it) }
        }
        return info(p)
    }

    @Suppress("DEPRECATION")
    private fun info(p: PackageInfo?): InfoApk? {
        p ?: return null
        val assinaturas: Array<Signature> = p.signingInfo?.apkContentsSigners ?: p.signatures ?: emptyArray()
        return InfoApk(p.packageName.orEmpty(), p.longVersionCode, assinaturas.map { certSha256(it.toByteArray()) })
    }

    companion object {
        /** SHA-256 do DER do certificado, em hex minúsculo (igual ao `apksigner --print-certs`). */
        fun certSha256(der: ByteArray): String = VerificaApk.hex(MessageDigest.getInstance("SHA-256").digest(der))
    }
}
