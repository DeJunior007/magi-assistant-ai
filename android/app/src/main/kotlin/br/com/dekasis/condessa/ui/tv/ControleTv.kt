package br.com.dekasis.condessa.ui.tv

import br.com.dekasis.condessa.rede.logica.AcaoPedido
import br.com.dekasis.condessa.rede.logica.CasaEstado
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.EstadoTv
import br.com.dekasis.condessa.rede.logica.TvInfo
import br.com.dekasis.condessa.ui.confirma.DuploToque
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class EstadoTelaTv(
    val carregando: Boolean = true,
    val casa: CasaEstado? = null,
    /** `503 casa_offline` (R4.4), mesmo sem `casa`. */
    val casaFora: Boolean = false,
    val tvId: String? = null,
    val aviso: String? = null,
    val erro: String? = null,
)

/** O que a tela desenha, derivado de [EstadoTelaTv] (puro). */
data class VistaTv(
    val semTv: Boolean,
    val tvs: List<TvInfo>,
    val tv: TvInfo?,
    val estado: EstadoTv?,
    val botoes: List<BotaoTv>,
    val habilitado: Boolean,
    /** Por que os botões estão cinza (R4.4); `null` = habilitados. */
    val motivo: String?,
    val digitar: Boolean,
)

/**
 * Controle da TV (R4): lista de `GET /v1/casa/estado`, botões das `caps`, desligar com 2º toque
 * em 3 s, vol ± repetindo a 200 ms, teclas de volume físicas. dono: A4.3.
 */
class ControleTv(private val cliente: ClienteAyanami, relogio: () -> Long) {
    private val duplo = DuploToque(relogio)
    private val _estado = MutableStateFlow(EstadoTelaTv())
    val estado: StateFlow<EstadoTelaTv> = _estado.asStateFlow()

    /** Ao abrir e a cada SSE `estado` (R4.1). [tvPadrao] = pref `tv_padrao` (id ou nome). */
    suspend fun carregar(tvPadrao: String? = null) {
        try {
            val casa = cliente.casaEstado()
            _estado.update { e ->
                val atual = e.tvId?.takeIf { id -> casa.tvs.any { it.id == id } }
                val inicial = atual ?: casa.tvs.firstOrNull { it.id == tvPadrao || it.nome == tvPadrao }?.id
                    ?: casa.tvs.firstOrNull { it.padrao }?.id ?: casa.tvs.firstOrNull()?.id
                e.copy(carregando = false, casa = casa, casaFora = !casa.online, tvId = inicial, erro = null)
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _estado.update { it.copy(carregando = false, casaFora = casaOffline(e) || it.casaFora, erro = fraseDe(e)) }
        }
    }

    fun escolher(tvId: String) {
        duplo.limpar()
        _estado.update { it.copy(tvId = tvId, aviso = null) }
    }

    fun vista(): VistaTv = vistaDe(_estado.value)

    /** Um toque. Cinza não faz nada; [BotaoTv.perigosa] só no 2º toque em 3 s (CA-M8). */
    suspend fun tocar(botao: BotaoTv) {
        val v = vista()
        val tv = v.tv ?: return
        if (!v.habilitado) return
        if (!botao.perigosa) {
            duplo.limpar() // outro botão no meio desarma o desligar
        } else if (!duplo.tocar("${tv.id}:${botao.chave}")) {
            _estado.update { it.copy(aviso = TOQUE_DE_NOVO) }
            return
        }
        enviar(tv, botao.fazer(v.estado))
    }

    suspend fun digitar(texto: String) {
        val v = vista()
        val tv = v.tv ?: return
        if (v.habilitado && v.digitar && texto.isNotBlank()) enviar(tv, pedidoTexto(texto))
    }

    /** Segurando vol ±: manda já e repete a cada [REPETE_MS] até cancelarem (ou [REPETE_MAX]). */
    suspend fun segurar(botao: BotaoTv) {
        repeat(if (botao.repete) REPETE_MAX else 1) { i ->
            if (i > 0) delay(REPETE_MS)
            tocar(botao)
        }
    }

    /** Tecla física de volume (R4.5); `true` = consumida (a TV tem `vol_step`). */
    suspend fun tecla(keyCode: Int): Boolean {
        val chave = chaveDaTecla(keyCode) ?: return false
        val botao = vista().botoes.firstOrNull { it.chave == chave } ?: return false
        tocar(botao)
        return true
    }

    /** Sem o 2º toque, o aviso "toque de novo" some (a tela chama depois de 3 s). */
    fun limparAviso() = _estado.update { it.copy(aviso = null) }

    private suspend fun enviar(tv: TvInfo, pedido: AcaoPedido) {
        try {
            val r = cliente.casaAcao(tv.id, pedido)
            val aviso = when {
                r.confirma != null -> "Confirme no cartão."
                r.ok -> r.fala.ifBlank { null }
                else -> r.fala.ifBlank { null } ?: r.motivo ?: "Não deu certo."
            }
            _estado.update { it.copy(aviso = aviso, casaFora = false) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _estado.update { it.copy(aviso = fraseDe(e), casaFora = casaOffline(e) || it.casaFora) }
        }
    }

    companion object {
        const val REPETE_MS = 200L
        const val REPETE_MAX = 50 // 10 s segurando: para sozinho, como o PWA
        const val SEM_TV = "Nenhuma TV pareada — no PC: magi-casa descobrir"
        const val COMO_PAREAR =
            "No PC, com a TV ligada na mesma rede: rode `magi-casa descobrir`, depois `magi-casa parear <tv>` " +
                "e aceite na TV. Ela aparece aqui sozinha."
        const val CASA_FORA = "A casa está fora do ar (PC desligado ou magi-casa parado)."
        const val TV_FORA = "TV fora da rede."
        const val TOQUE_DE_NOVO = "Toque de novo em 3 s para desligar."

        private fun casaOffline(e: Exception) = e is ErroAyanami.Http && e.codigo == "casa_offline"

        private fun fraseDe(e: Exception): String = when {
            casaOffline(e) -> CASA_FORA
            e is ErroAyanami -> e.frase
            else -> "Não consegui falar com a Ayanami."
        }

        fun vistaDe(e: EstadoTelaTv): VistaTv {
            val casa = e.casa
            val tvs = casa?.tvs.orEmpty()
            val tv = tvs.firstOrNull { it.id == e.tvId }
            val est = tv?.let { t -> casa?.estados?.firstOrNull { it.id == t.id } }
            val motivo = when {
                e.casaFora || casa?.online == false -> CASA_FORA
                est?.online == false -> TV_FORA
                casa == null -> e.erro ?: "Carregando…"
                else -> null
            }
            return VistaTv(
                semTv = casa != null && tvs.isEmpty(),
                tvs = tvs,
                tv = tv,
                estado = est,
                botoes = tv?.let { botoesDaTv(it, casa?.apps.orEmpty()) }.orEmpty(),
                habilitado = motivo == null && tv != null,
                motivo = motivo,
                digitar = tv?.caps?.contains("text") == true,
            )
        }
    }
}
