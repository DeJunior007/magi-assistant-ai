package br.com.dekasis.condessa.rede.android

import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.VerificaApk
import br.com.dekasis.condessa.rede.logica.VersaoApp
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import java.io.File

/** NADA | DISPONIVEL(v) | OBRIGATORIA(v) (minimo > atual). dono: A5.1. */
sealed interface EstadoUpdate {
    data object Nada : EstadoUpdate
    data class Disponivel(val v: VersaoApp) : EstadoUpdate
    data class Obrigatoria(val v: VersaoApp) : EstadoUpdate
}

/** dono: A5.1. */
interface Atualizador {
    suspend fun verificar(): EstadoUpdate
    /** sha256 + cert + pacote; falha → apaga e lança. */
    suspend fun baixarEConferir(v: VersaoApp): File
    /** Só com a `MaquinaCondessa` em DORMINDO (R8.5). */
    suspend fun instalar(apk: File)
}

/** Pacote, `versionCode` e SHA-256 (hex) dos certificados de um APK. A5.1. */
data class InfoApk(val pacote: String, val versionCode: Long, val certs: List<String>)

/** O que só o Android sabe (`PackageManager`); o `:app` implementa em `update/`. A5.1. */
interface PlataformaApk {
    fun instalado(): InfoApk
    /** `getPackageArchiveInfo(GET_SIGNING_CERTIFICATES)`; `null` = não é um APK legível. */
    fun lerArquivo(apk: File): InfoApk?
}

/** `PackageInstaller.Session` no `:app` (`update/Instalador`). A5.1. */
fun interface PortaInstalacao {
    suspend fun instalar(apk: File)
}

/** APK recusado pela conferência (spec §7): o arquivo já foi apagado. */
class ApkRecusado(val motivo: VerificaApk.Resultado) : Exception("update_recusado:${motivo.name.lowercase()}")

/**
 * Fluxo da spec §7 sem Android: [dir] = `cacheDir/update`; [dormindo] = a máquina em DORMINDO (o
 * `:app` mapeia o `UiEstado`); [bloqueio] liga com `minimo > instalado` (R8.4, o `:app` leva ao
 * `bloqueioUpdate`); [log] recebe `update_recusado:<motivo>`. Uma versão recusada não é tentada de
 * novo: só a próxima (arquivo `recusada`). dono: A5.1.
 */
class AtualizadorReal(
    private val cliente: ClienteAyanami,
    private val dir: File,
    private val plataforma: PlataformaApk,
    private val instalacao: PortaInstalacao,
    private val dormindo: Flow<Boolean>,
    private val log: (String) -> Unit = {},
    private val tentativas: Int = 3,
) : Atualizador {
    private val bloqueioMut = MutableStateFlow(false)
    val bloqueio: StateFlow<Boolean> = bloqueioMut.asStateFlow()

    private val marcaRecusada get() = File(dir, "recusada")

    /** 404 em `/v1/app/versao` = nada publicado → [EstadoUpdate.Nada], sem erro. */
    override suspend fun verificar(): EstadoUpdate {
        val v = cliente.appVersao() ?: return EstadoUpdate.Nada.also { bloqueioMut.value = false }
        val atual = plataforma.instalado().versionCode
        val obrigatoria = v.minimo > atual
        bloqueioMut.value = obrigatoria
        return when {
            obrigatoria -> EstadoUpdate.Obrigatoria(v)
            v.versionCode > atual && v.versionCode.toString() != recusada() -> EstadoUpdate.Disponivel(v)
            else -> EstadoUpdate.Nada
        }
    }

    override suspend fun baixarEConferir(v: VersaoApp): File {
        dir.mkdirs()
        val apk = File(dir, "condessa-${v.versionCode}.apk")
        dir.listFiles { f -> f.name.startsWith("condessa-") && f != apk }?.forEach { it.delete() }
        if (v.versionCode.toString() == recusada()) {
            apk.delete()
            throw ApkRecusado(VerificaApk.Resultado.SHA)
        }
        baixar(v, apk)
        val info = plataforma.lerArquivo(apk)
        val inst = plataforma.instalado()
        val r = if (info == null) {
            VerificaApk.Resultado.PACOTE
        } else {
            VerificaApk.confere(
                v, VerificaApk.sha256Hex(apk), info.certs, info.pacote, inst.certs, inst.pacote, info.versionCode,
            )
        }
        if (r != VerificaApk.Resultado.OK) {
            apk.delete()
            marcaRecusada.writeText(v.versionCode.toString())
            val e = ApkRecusado(r)
            log(e.message.orEmpty())
            throw e
        }
        return apk
    }

    /** Espera DORMINDO (R8.5) e entrega ao `PackageInstaller`. */
    override suspend fun instalar(apk: File) {
        dormindo.first { it }
        instalacao.instalar(apk)
    }

    /** `Range` retoma o que já está no disco; corte de rede tenta de novo até [tentativas]. */
    private suspend fun baixar(v: VersaoApp, apk: File) {
        if (apk.length() > v.bytes) apk.delete()
        if (apk.exists() && apk.length() == v.bytes) return
        var ultimo: ErroAyanami.SemConexao? = null
        repeat(tentativas) {
            try {
                cliente.baixarApk(apk, apk.length())
                return // tamanho errado cai no SHA da conferência
            } catch (e: ErroAyanami.SemConexao) {
                ultimo = e
            }
        }
        throw checkNotNull(ultimo)
    }

    private fun recusada(): String? = marcaRecusada.takeIf { it.exists() }?.readText()?.trim()
}
