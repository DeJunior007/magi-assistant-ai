package br.com.dekasis.condessa.estado

import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.Diagnostico
import br.com.dekasis.condessa.voz.logica.Gatilho
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

// Contratos da spec §2 (`:app estado/`, puro). dono: A4.1.
// `Gatilho` vive em `:voz` e `Conexao` em `:rede` (o `:app` depende deles; o contrário faria ciclo).

enum class EstadoCondessa { DORMINDO, OUVINDO, PENSANDO, FALANDO }

enum class Modo { PC, NUVEM, DESCONHECIDO }

/** Faixa da tela A (spec §3.3). dono: A4.1. */
data class Faixa(val texto: String, val acao: String? = null)

/** Entrada da máquina (design §3). */
sealed interface Evento {
    data class Acordar(val gatilho: Gatilho) : Evento
    data object Soltar : Evento
    data object Cancelar : Evento
    data class Aceito(val turno: String, val modo: Modo) : Evento
    data class Ouvido(val turno: String, val texto: String) : Evento
    data class Texto(val turno: String, val texto: String) : Evento
    data class Fim(val turno: String, val ok: Boolean, val audio: Boolean, val erro: String?) : Evento
    data object AudioComecou : Evento
    data object AudioAcabou : Evento
    data class Erro(val frase: String) : Evento
    data class Tique(val agoraMs: Long) : Evento

    /** A1.2 `Conectividade.estado` → faixa da spec §3.3. */
    data class MudouConexao(val conexao: Conexao) : Evento

    /** A5.1 `Atualizador.bloqueio` → `bloqueioUpdate` (R8.4). */
    data class Bloqueio(val ligado: Boolean) : Evento
}

data class UiEstado(
    val condessa: EstadoCondessa,
    val turno: String?,
    val modo: Modo,
    val conexao: Conexao,
    val legenda: String,
    val falaPedro: String,
    val faixa: Faixa?,
    val bloqueioUpdate: Boolean,
)

/**
 * Máquina da Condessa (spec §2, design §3): única porta [tratar]; pura, testável sem Android.
 * `DORMINDO` fecha o turno ([UiEstado.turno] `null`), então evento atrasado de turno é descartado;
 * a legenda e a fala do Pedro ficam na tela até o próximo `Acordar`. dono: A4.1.
 */
class MaquinaCondessa(private val relogio: () -> Long) {
    private val _estado = MutableStateFlow(
        UiEstado(EstadoCondessa.DORMINDO, null, Modo.DESCONHECIDO, Conexao.OK, "", "", null, false),
    )
    val estado: StateFlow<UiEstado> = _estado.asStateFlow()

    // Só valem com turno aberto; `dormir` zera.
    private var aceitoMs: Long? = null
    private var fimVisto = false
    private var audioAcabou = false
    private var dormirEmMs: Long? = null

    @Synchronized
    fun tratar(e: Evento) {
        val s = _estado.value
        when (e) {
            is Evento.Acordar -> acordar(s)
            Evento.Soltar -> if (s.condessa == EstadoCondessa.OUVINDO) _estado.value = s.copy(condessa = EstadoCondessa.PENSANDO)
            Evento.Cancelar -> if (s.condessa == EstadoCondessa.OUVINDO) dormir(s)
            is Evento.Aceito -> if (s.condessa == EstadoCondessa.PENSANDO && s.turno == null) {
                aceitoMs = relogio()
                _estado.value = s.copy(turno = e.turno, modo = e.modo)
            }
            is Evento.Ouvido -> if (e.turno == s.turno) _estado.value = s.copy(falaPedro = e.texto)
            is Evento.Texto -> if (e.turno == s.turno) _estado.value = s.copy(legenda = e.texto)
            is Evento.Fim -> if (e.turno == s.turno && !fimVisto) fim(s, e)
            Evento.AudioComecou -> if (s.condessa == EstadoCondessa.PENSANDO && s.turno != null) {
                _estado.value = s.copy(condessa = EstadoCondessa.FALANDO)
            }
            Evento.AudioAcabou -> if (s.turno != null) {
                audioAcabou = true
                if (fimVisto) depoisDoAudio(s)
            }
            is Evento.Erro -> dormir(s.copy(legenda = e.frase))
            is Evento.Tique -> if (s.turno != null) tique(s, e.agoraMs)
            is Evento.MudouConexao -> _estado.value = s.copy(conexao = e.conexao, faixa = faixa(e.conexao, s.bloqueioUpdate))
            is Evento.Bloqueio -> _estado.value = s.copy(bloqueioUpdate = e.ligado, faixa = faixa(s.conexao, e.ligado))
        }
    }

    private fun acordar(s: UiEstado) {
        if (s.bloqueioUpdate) {
            _estado.value = s.copy(faixa = FAIXA_UPDATE) // R8.4
        } else if (s.condessa == EstadoCondessa.DORMINDO || s.condessa == EstadoCondessa.FALANDO) {
            zerarTurno()
            _estado.value = s.copy(condessa = EstadoCondessa.OUVINDO, turno = null, legenda = "", falaPedro = "")
        }
    }

    private fun fim(s: UiEstado, e: Evento.Fim) {
        fimVisto = true
        val comLegenda = if (!e.ok && s.legenda.isBlank()) s.copy(legenda = NAO_RESPONDEU) else s
        when {
            !e.audio -> dormir(comLegenda)
            audioAcabou -> depoisDoAudio(comLegenda)
            else -> _estado.value = comLegenda
        }
    }

    /** O áudio terminou e o `Fim` já veio: se nem chegou a tocar (`410`) só a legenda; se tocou, +1,5 s. */
    private fun depoisDoAudio(s: UiEstado) {
        if (s.condessa == EstadoCondessa.PENSANDO) {
            dormir(s)
        } else {
            _estado.value = s
            dormirEmMs = relogio() + DEPOIS_DO_AUDIO_MS
        }
    }

    private fun tique(s: UiEstado, agoraMs: Long) {
        val prazoDormir = dormirEmMs
        val semResposta = aceitoMs?.let { agoraMs - it >= SEM_FIM_MS } == true
        when {
            prazoDormir != null && agoraMs >= prazoDormir -> dormir(s)
            !semResposta -> Unit
            !fimVisto -> dormir(s.copy(legenda = NAO_RESPONDEU)) // R3.6
            s.condessa == EstadoCondessa.PENSANDO -> dormir(s) // o fim prometeu áudio que nunca veio
        }
    }

    private fun dormir(s: UiEstado) {
        zerarTurno()
        _estado.value = s.copy(condessa = EstadoCondessa.DORMINDO, turno = null)
    }

    private fun zerarTurno() {
        aceitoMs = null
        fimVisto = false
        audioAcabou = false
        dormirEmMs = null
    }

    /** Spec §3.3: update obrigatório manda na faixa; `CASA_FORA` só aparece na TV. */
    private fun faixa(c: Conexao, bloqueio: Boolean): Faixa? = when {
        bloqueio -> FAIXA_UPDATE
        c == Conexao.CASA_FORA -> null
        else -> Diagnostico.faixa(c)?.let { texto ->
            Faixa(
                texto,
                when (c) {
                    Conexao.SEM_TAILSCALE -> "Abrir Tailscale"
                    Conexao.AYANAMI_FORA -> "Tentar de novo"
                    else -> null
                },
            )
        }
    }

    companion object {
        const val SEM_FIM_MS = 50_000L
        const val DEPOIS_DO_AUDIO_MS = 1_500L
        const val NAO_RESPONDEU = "Ela não respondeu; tenta de novo?"
        val FAIXA_UPDATE = Faixa("Atualize para continuar.", "Atualizar")
    }
}
