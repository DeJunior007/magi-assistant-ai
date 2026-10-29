package br.com.dekasis.condessa.retrato.android

import br.com.dekasis.condessa.retrato.logica.JsonMini
import br.com.dekasis.condessa.retrato.logica.Manifesto
import br.com.dekasis.condessa.retrato.logica.ResultadoRetrato
import br.com.dekasis.condessa.retrato.logica.RetratoFonte
import br.com.dekasis.condessa.retrato.logica.RetratoPacote
import java.io.File
import java.io.IOException
import java.security.MessageDigest
import java.util.zip.ZipFile
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

/** Um arquivo do `GET /v1/retrato/versao` (`pacotes[lado]` ou `modelos`). */
data class ArquivoRemoto(val sha256: String, val bytes: Long)

/** `GET /v1/retrato/versao` sem depender do `:rede` (o `:app` adapta o `RetratoVersao`). */
data class VersaoRemota(
    val versao: String,
    val pacotes: Map<Int, ArquivoRemoto>,
    val modelos: ArquivoRemoto?,
    val gerando: Boolean = false,
)

/**
 * Porta para a Ayanami usada pelo [RetratoCache]. O `:app` liga ao `ClienteAyanami`
 * (`retratoVersao`/`baixarRetrato`/`baixarModelos`), que já faz o `Range` e a guarda de host.
 */
interface OrigemRetrato {
    /** `null` = sem arte (404). */
    suspend fun versao(): VersaoRemota?

    /** Baixa o zip do `lado` em [destino] a partir do byte [aPartirDe] (`Range`); devolve o tamanho final. */
    suspend fun baixarPacote(lado: Int, destino: File, aPartirDe: Long): Long

    /** Baixa o `modelos.zip` inteiro em [destino]; devolve o tamanho. */
    suspend fun baixarModelos(destino: File): Long
}

/**
 * Cache do pacote do retrato e do `modelos.zip` (spec §4.2) em `noBackupFilesDir` ([raiz]):
 * `retrato/tmp.zip` (retoma por `Range`), confere o sha256 do zip e de cada arquivo pelo manifesto,
 * extrai em `retrato/<versao>-<lado>/`, troca o ponteiro `retrato/atual` (escrita atômica) e apaga a
 * anterior. Sem `NOT_METERED` ([redeMedida]) e sem [atualizar] com `permitirMovel`, não baixa: põe o
 * tamanho em [perguntaMovel] para a UI perguntar ("Baixar a arte (≈ N MB) pelo 4G?"). Falha mantém a
 * versão anterior (ou nenhuma → placeholder). Os modelos vão para `modelos/<sha>/` pelo mesmo fluxo.
 * dono: A2.2.
 */
class RetratoCache(
    private val raiz: File,
    private val origem: OrigemRetrato,
    private val redeMedida: () -> Boolean,
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : RetratoFonte {
    private val trava = Mutex()
    private val dirRetrato = File(raiz, "retrato")
    private val dirModelos = File(raiz, "modelos")
    private var emMemoria: RetratoPacote? = null
    private val _perguntaMovel = MutableStateFlow<Long?>(null)

    /** Bytes a baixar pelo 4G esperando o "sim" da pessoa (`null` = nada pendente). */
    val perguntaMovel: StateFlow<Long?> = _perguntaMovel.asStateFlow()

    /** Altura útil do Canvas do retrato em px; decide o lado (768 ≥ 1100 px, senão 512). */
    @Volatile var alturaUtilPx: Int = 0

    override suspend fun atual(): RetratoPacote? = withContext(io) {
        trava.withLock { lerAtual() }
    }

    override suspend fun atualizar(permitirMovel: Boolean): ResultadoRetrato = withContext(io) {
        trava.withLock {
            val tinha = lerAtual()
            val semMudanca = if (tinha != null) ResultadoRetrato.ATUAL else ResultadoRetrato.SEM_ARTE
            val v = try {
                origem.versao()
            } catch (e: IOException) {
                return@withLock ResultadoRetrato.ERRO
            } catch (e: RuntimeException) {
                return@withLock ResultadoRetrato.ERRO
            } ?: return@withLock semMudanca
            val lado = escolherLado(ladoPara(alturaUtilPx), v.pacotes.keys) ?: return@withLock semMudanca
            val arq = v.pacotes.getValue(lado)
            val nome = "${v.versao}-$lado"
            if (tinha != null && tinha.dir.name == nome) return@withLock ResultadoRetrato.ATUAL
            if (redeMedida() && !permitirMovel) {
                _perguntaMovel.value = arq.bytes
                return@withLock semMudanca
            }
            _perguntaMovel.value = null
            val ok = baixarEInstalar(
                dir = dirRetrato, nome = nome, arq = arq, retomar = true,
                baixar = { destino, de -> origem.baixarPacote(lado, destino, de) },
                conferir = { pasta -> conferirManifesto(pasta, v.versao, lado) },
            )
            if (!ok) return@withLock ResultadoRetrato.ERRO
            emMemoria = null
            if (lerAtual() != null) ResultadoRetrato.BAIXADO else ResultadoRetrato.ERRO
        }
    }

    /** Pasta dos modelos de wake word (`modelos/<sha>/`) ou `null`. */
    suspend fun modelosAtuais(): File? = withContext(io) {
        trava.withLock { ponteiro(dirModelos)?.takeIf { File(it, "modelos.json").isFile } }
    }

    /** Mesmo fluxo do pacote para o `modelos.zip` (sem `Range`: a rota não retoma). */
    suspend fun atualizarModelos(permitirMovel: Boolean): ResultadoRetrato = withContext(io) {
        trava.withLock {
            val tinha = ponteiro(dirModelos)
            val semMudanca = if (tinha != null) ResultadoRetrato.ATUAL else ResultadoRetrato.SEM_ARTE
            val arq = try {
                origem.versao()?.modelos
            } catch (e: IOException) {
                return@withLock ResultadoRetrato.ERRO
            } catch (e: RuntimeException) {
                return@withLock ResultadoRetrato.ERRO
            } ?: return@withLock semMudanca
            val nome = arq.sha256.lowercase()
            if (tinha?.name == nome) return@withLock ResultadoRetrato.ATUAL
            if (redeMedida() && !permitirMovel) {
                _perguntaMovel.value = arq.bytes
                return@withLock semMudanca
            }
            val ok = baixarEInstalar(
                dir = dirModelos, nome = nome, arq = arq, retomar = false,
                baixar = { destino, _ -> origem.baixarModelos(destino) },
                conferir = { pasta -> conferirShas(pasta, "modelos.json") },
            )
            if (ok) ResultadoRetrato.BAIXADO else ResultadoRetrato.ERRO
        }
    }

    // --- miúdos ---------------------------------------------------------------------------

    private fun lerAtual(): RetratoPacote? {
        emMemoria?.let { if (it.dir.isDirectory) return it }
        val pasta = ponteiro(dirRetrato) ?: return null
        val m = try {
            Manifesto.ler(File(pasta, MANIFESTO).readText())
        } catch (e: IOException) {
            return null
        } catch (e: IllegalArgumentException) {
            return null
        }
        return RetratoPacote(m.versao, m.lado, m, pasta).also { emMemoria = it }
    }

    private fun ponteiro(dir: File): File? {
        val nome = try {
            File(dir, ATUAL).takeIf { it.isFile }?.readText()?.trim()
        } catch (e: IOException) {
            null
        } ?: return null
        if (!nomeSeguro(nome)) return null
        return File(dir, nome).takeIf { it.isDirectory }
    }

    /**
     * Baixa em `tmp.zip`, confere o sha do zip, extrai em `<nome>.novo/`, roda [conferir], renomeia,
     * troca o ponteiro e apaga o resto. Corte de rede mantém o `tmp.zip` (com `alvo`) para retomar.
     */
    private suspend fun baixarEInstalar(
        dir: File,
        nome: String,
        arq: ArquivoRemoto,
        retomar: Boolean,
        baixar: suspend (File, Long) -> Long,
        conferir: (File) -> Boolean,
    ): Boolean {
        if (!nomeSeguro(nome)) return false
        dir.mkdirs()
        val tmp = File(dir, TMP)
        val alvo = File(dir, TMP_ALVO)
        val chave = "$nome ${arq.sha256.lowercase()}"
        val alvoAntigo = try { alvo.takeIf { it.isFile }?.readText() } catch (e: IOException) { null }
        if (!retomar || alvoAntigo != chave || tmp.length() > arq.bytes) tmp.delete()
        alvo.writeText(chave)
        try {
            baixar(tmp, if (tmp.isFile) tmp.length() else 0L)
        } catch (e: IOException) {
            return false
        } catch (e: RuntimeException) {
            return false
        }
        if (!sha256Hex(tmp).equals(arq.sha256, ignoreCase = true)) {
            tmp.delete(); alvo.delete()
            return false
        }
        val novo = File(dir, "$nome$NOVO")
        novo.deleteRecursively()
        val ok = try {
            extrairSeguro(tmp, novo) && conferir(novo)
        } catch (e: IOException) {
            false
        } catch (e: IllegalArgumentException) {
            false
        }
        tmp.delete(); alvo.delete()
        if (!ok) {
            novo.deleteRecursively()
            return false
        }
        val final = File(dir, nome)
        final.deleteRecursively()
        if (!novo.renameTo(final)) {
            novo.deleteRecursively()
            return false
        }
        gravarAtomico(File(dir, ATUAL), nome)
        dir.listFiles()?.forEach { f ->
            if (f.name != nome && f.name != ATUAL) f.deleteRecursively()
        }
        return true
    }

    private fun conferirManifesto(pasta: File, versao: String, lado: Int): Boolean {
        val m = Manifesto.ler(File(pasta, MANIFESTO).readText())
        if (m.versao != versao || m.lado != lado) return false
        val usados = m.camadas.mapNotNull { it.arq } + m.olhos.values.map { it.arq } + m.bocas.values.map { it.arq }
        if (usados.any { it !in m.arquivos }) return false
        return conferirMapa(pasta, m.arquivos)
    }

    private fun conferirShas(pasta: File, indice: String): Boolean {
        val j = JsonMini.ler(File(pasta, indice).readText()) as? Map<*, *> ?: return false
        val sha = (j["sha256"] as? Map<*, *> ?: return false).entries.associate { (k, v) ->
            Manifesto.caminhoSeguro(k.toString()) to (v as? String ?: return false)
        }
        return conferirMapa(pasta, sha)
    }

    private fun conferirMapa(pasta: File, sha: Map<String, String>): Boolean = sha.all { (caminho, esperado) ->
        val f = File(pasta, caminho)
        f.isFile && sha256Hex(f).equals(esperado, ignoreCase = true)
    }

    companion object {
        const val MANIFESTO = "manifesto.json"
        private const val ATUAL = "atual"
        private const val TMP = "tmp.zip"
        private const val TMP_ALVO = "tmp.alvo"
        private const val NOVO = ".novo"

        /** Teto do conteúdo extraído (o zip 768 tem ≤ 15 MB; folga para o `modelos.zip`). */
        const val TETO_EXTRAIDO: Long = 256L * 1024 * 1024

        /** Altura do retângulo do retrato (px) → lado do pacote (D10). */
        fun ladoPara(alturaPx: Int): Int = if (alturaPx >= 1100) 768 else 512

        /** O lado preferido se a Ayanami tem; senão o outro disponível (maior primeiro). */
        fun escolherLado(preferido: Int, disponiveis: Set<Int>): Int? =
            if (preferido in disponiveis) preferido else disponiveis.maxOrNull()

        /** "Baixar a arte (≈ N MB) pelo 4G?" */
        fun fraseMovel(bytes: Long): String {
            val mb = (bytes + 512 * 1024) / (1024 * 1024)
            return "Baixar a arte (≈ ${mb.coerceAtLeast(1)} MB) pelo 4G?"
        }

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
            return md.digest().joinToString("") { "%02x".format(it) }
        }

        /**
         * Extrai [zip] em [destino] recusando nome absoluto, com `..`, `\` ou `:`, nome repetido e
         * conteúdo acima de [teto] (contado no que se lê, não no cabeçalho). Recusa → `false`
         * (o chamador apaga a pasta).
         */
        fun extrairSeguro(zip: File, destino: File, teto: Long = TETO_EXTRAIDO): Boolean {
            destino.mkdirs()
            val base = destino.canonicalFile
            var total = 0L
            val vistos = HashSet<String>()
            ZipFile(zip).use { z ->
                for (e in z.entries()) {
                    val nome = e.name.removeSuffix("/")
                    try {
                        Manifesto.caminhoSeguro(nome)
                    } catch (_: IllegalArgumentException) {
                        return false
                    }
                    if (!vistos.add(nome)) return false
                    val f = File(base, nome)
                    if (!f.canonicalPath.startsWith(base.path + File.separator)) return false
                    if (e.isDirectory) {
                        f.mkdirs(); continue
                    }
                    f.parentFile?.mkdirs()
                    z.getInputStream(e).use { ent ->
                        f.outputStream().use { sai ->
                            val buf = ByteArray(64 * 1024)
                            while (true) {
                                val n = ent.read(buf)
                                if (n < 0) break
                                total += n
                                if (total > teto) return false
                                sai.write(buf, 0, n)
                            }
                        }
                    }
                }
            }
            return true
        }

        private fun nomeSeguro(nome: String): Boolean =
            nome.isNotEmpty() && nome.length <= 160 && nome.all { it.isLetterOrDigit() || it == '-' || it == '_' || it == '.' } &&
                nome != "." && nome != ".." && !nome.endsWith(NOVO) && nome != TMP && nome != ATUAL

        private fun gravarAtomico(f: File, texto: String) {
            val t = File(f.parentFile, "${f.name}.tmp")
            t.writeText(texto)
            if (!t.renameTo(f)) {
                f.delete()
                if (!t.renameTo(f)) throw IOException("ponteiro: renomear falhou")
            }
        }
    }
}
