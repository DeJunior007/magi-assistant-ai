package br.com.dekasis.condessa.ui.ajustes

import br.com.dekasis.condessa.rede.android.EstadoUpdate
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.Preferencias
import br.com.dekasis.condessa.retrato.logica.ResultadoRetrato
import br.com.dekasis.condessa.update.EstadoPermissao
import br.com.dekasis.condessa.update.PermissaoInstalar
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/** Chaves do DataStore `prefs` (tabela da spec §8.2) e se vão à Ayanami. dono: A4.4. */
enum class Chave(val nome: String, val sincroniza: Boolean) {
    NOME("nome", false),
    PUSH("push", true),
    PUSH_COM_PC("push_com_pc", true),
    SILENCIO("silencio", true),
    TV_PADRAO("tv_padrao", true),
    VOZ_EM_TEXTO("voz_em_texto", true),
    ESCUTA_APP_ABERTO("escuta_app_aberto", false),
    ESCUTA_SEGUNDO_PLANO("escuta_segundo_plano", false),
    SAIDA_AUDIO("saida_audio", false),
}

/** Os padrões da tabela §8.2. `saida_audio`: `auto` ou `alto_falante` (o que o `Grafo` lê). */
data class PrefsAjustes(
    val nome: String = "celular-pedro",
    val push: Boolean = true,
    val pushComPc: Boolean = true,
    val silencio: String = "23:00-07:30",
    val tvPadrao: String? = null,
    val vozEmTexto: Boolean = false,
    val escutaAppAberto: Boolean = true,
    val escutaSegundoPlano: Boolean = false,
    val saidaAudio: String = SAIDA_AUTO,
) {
    /** O corpo de `PUT /v1/dispositivo/preferencias`: só as linhas que sincronizam. */
    fun paraAyanami() = Preferencias(push = push, pushComPc = pushComPc, silencio = silencio, tvPadrao = tvPadrao, vozEmTexto = vozEmTexto)

    companion object {
        const val SAIDA_AUTO = "auto"
        const val SAIDA_ALTO_FALANTE = "alto_falante"
    }
}

/** Onde as preferências moram (DataStore no app, mapa nos testes). */
interface LojaPrefs {
    suspend fun ler(): PrefsAjustes
    suspend fun gravar(p: PrefsAjustes)
}

data class EstadoAjustes(
    val prefs: PrefsAjustes = PrefsAjustes(),
    val aviso: String? = null,
    val sincronizando: Boolean = false,
    val saindo: Boolean = false,
)

/**
 * Lógica dos Ajustes (R5.5): grava no aparelho primeiro; mudança numa chave que sincroniza manda o
 * conjunto inteiro à Ayanami ([sincronizar] = `ClienteAyanami.preferencias`). Falha de rede não
 * desfaz o local: fica [pendente] e vai junto na próxima mudança ou em [carregar]. dono: A4.4.
 */
class ControleAjustes(
    private val loja: LojaPrefs,
    private val sincronizar: suspend (Preferencias) -> Unit,
    private val sairDaAyanami: suspend () -> Unit,
    private val aoSair: () -> Unit,
) {
    private val _estado = MutableStateFlow(EstadoAjustes())
    val estado: StateFlow<EstadoAjustes> = _estado.asStateFlow()

    var pendente = false
        private set

    suspend fun carregar() {
        _estado.update { it.copy(prefs = loja.ler()) }
        if (pendente) enviar()
    }

    suspend fun push(v: Boolean) = aplicar(Chave.PUSH) { it.copy(push = v) }
    suspend fun pushComPc(v: Boolean) = aplicar(Chave.PUSH_COM_PC) { it.copy(pushComPc = v) }
    suspend fun tvPadrao(v: String?) = aplicar(Chave.TV_PADRAO) { it.copy(tvPadrao = v) }
    suspend fun vozEmTexto(v: Boolean) = aplicar(Chave.VOZ_EM_TEXTO) { it.copy(vozEmTexto = v) }
    suspend fun escutaAppAberto(v: Boolean) = aplicar(Chave.ESCUTA_APP_ABERTO) { it.copy(escutaAppAberto = v) }
    suspend fun escutaSegundoPlano(v: Boolean) = aplicar(Chave.ESCUTA_SEGUNDO_PLANO) { it.copy(escutaSegundoPlano = v) }
    suspend fun saidaAudio(v: String) = aplicar(Chave.SAIDA_AUDIO) { it.copy(saidaAudio = v) }

    /** `""` desliga o silêncio; fora do formato `HH:MM-HH:MM` não grava. */
    suspend fun silencio(v: String) {
        val t = v.trim()
        if (t.isNotEmpty() && !silencioValido(t)) {
            _estado.update { it.copy(aviso = "Silêncio no formato 23:00-07:30.") }
            return
        }
        aplicar(Chave.SILENCIO) { it.copy(silencio = t) }
    }

    /** Sai da Ayanami (`DELETE /v1/dispositivo`; o cofre é apagado mesmo com ela fora) e vai a Parear. */
    suspend fun sair() {
        if (_estado.value.saindo) return
        _estado.update { it.copy(saindo = true) }
        try {
            sairDaAyanami()
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // O token local já foi apagado; a Ayanami revoga pelo HUD se não ouviu.
        }
        _estado.update { it.copy(saindo = false) }
        aoSair()
    }

    fun dispensarAviso() = _estado.update { it.copy(aviso = null) }

    private suspend fun aplicar(chave: Chave, mudar: (PrefsAjustes) -> PrefsAjustes) {
        val novo = mudar(_estado.value.prefs)
        if (novo == _estado.value.prefs) return
        loja.gravar(novo)
        _estado.update { it.copy(prefs = novo, aviso = null) }
        if (chave.sincroniza || pendente) enviar()
    }

    private suspend fun enviar() {
        _estado.update { it.copy(sincronizando = true) }
        try {
            sincronizar(_estado.value.prefs.paraAyanami())
            pendente = false
            _estado.update { it.copy(sincronizando = false) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: ErroAyanami) {
            falhou(e.frase)
        } catch (e: Exception) {
            falhou("Sem conexão com a Ayanami.")
        }
    }

    private fun falhou(frase: String) {
        pendente = true
        _estado.update { it.copy(sincronizando = false, aviso = "Gravado no aparelho; a Ayanami recebe depois. $frase") }
    }

    companion object {
        private val HORA = "([01]\\d|2[0-3]):[0-5]\\d"
        private val SILENCIO = Regex("$HORA-$HORA")

        fun silencioValido(s: String): Boolean = SILENCIO.matches(s)

        /** Resposta do "Baixar a arte de novo". */
        fun fraseArte(r: ResultadoRetrato): String = when (r) {
            ResultadoRetrato.ATUAL -> "A arte já é a mais nova."
            ResultadoRetrato.BAIXADO -> "Arte nova baixada."
            ResultadoRetrato.SEM_ARTE -> "Ainda não há retrato na Ayanami."
            ResultadoRetrato.ERRO -> "Não consegui baixar a arte; tenta de novo."
        }

        /** Linha "Versão" dos Ajustes: o estado do `Atualizador` e a permissão de instalar. */
        fun textoUpdate(e: EstadoUpdate, permissao: EstadoPermissao): String? = when (e) {
            EstadoUpdate.Nada -> null
            else -> if (permissao != EstadoPermissao.PODE) {
                PermissaoInstalar.FAIXA_AJUSTES
            } else {
                val v = (e as? EstadoUpdate.Disponivel)?.v ?: (e as EstadoUpdate.Obrigatoria).v
                "Versão ${v.versionName} a caminho; instala quando ela estiver dormindo."
            }
        }
    }
}

/**
 * 7 toques seguidos na versão abrem o Diagnóstico (spec §3.4); toque depois de [intervaloMs] de
 * silêncio recomeça a conta. Relógio injetado. dono: A4.4.
 */
class ContadorToques(private val relogio: () -> Long, private val alvo: Int = 7, private val intervaloMs: Long = 1_000) {
    private var n = 0
    private var ultimo = Long.MIN_VALUE

    /** `true` no [alvo]-ésimo toque (e zera). */
    fun tocar(): Boolean {
        val agora = relogio()
        n = if (ultimo != Long.MIN_VALUE && agora - ultimo <= intervaloMs) n + 1 else 1
        ultimo = agora
        if (n < alvo) return false
        n = 0
        ultimo = Long.MIN_VALUE
        return true
    }
}
