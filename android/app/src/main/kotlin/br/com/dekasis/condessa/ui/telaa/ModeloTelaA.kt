package br.com.dekasis.condessa.ui.telaa

import br.com.dekasis.condessa.estado.EstadoCondessa
import br.com.dekasis.condessa.estado.Faixa
import br.com.dekasis.condessa.estado.MaquinaCondessa
import br.com.dekasis.condessa.estado.Modo
import br.com.dekasis.condessa.estado.UiEstado
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.retrato.logica.EstadoRetrato
import kotlin.math.exp
import kotlin.math.max

// O que a tela A mostra, sem Compose nem Android (CA-M5, CA-M6 em JVM). dono: A4.2.

/** R1.4. */
fun rotuloEstado(e: EstadoCondessa): String = when (e) {
    EstadoCondessa.DORMINDO -> "EM ESPERA"
    EstadoCondessa.OUVINDO -> "OUVINDO"
    EstadoCondessa.PENSANDO -> "PENSANDO"
    EstadoCondessa.FALANDO -> "FALANDO"
}

enum class TomModo { OK, LILAS, SECUNDARIO }

data class RotuloModo(val texto: String, val tom: TomModo)

/** R3.4. */
fun rotuloModo(m: Modo): RotuloModo = when (m) {
    Modo.PC -> RotuloModo("PC ● ONLINE", TomModo.OK)
    Modo.NUVEM -> RotuloModo("NUVEM", TomModo.LILAS)
    Modo.DESCONHECIDO -> RotuloModo("—", TomModo.SECUNDARIO)
}

/**
 * R3.4: com turno aberto vale o `modo` do `202`; fora dele, o `online.pc` do último `/saude`, que é mais
 * recente. Sem `/saude`, fica o do último turno.
 */
fun modoExibido(ui: UiEstado, pcOnline: Boolean?): Modo = when {
    ui.turno != null || pcOnline == null -> ui.modo
    pcOnline -> Modo.PC
    else -> Modo.NUVEM
}

enum class AcaoFaixa { ABRIR_TAILSCALE, TENTAR_DE_NOVO, ATUALIZAR }

data class FaixaVista(val texto: String, val acao: AcaoFaixa?)

/** A máquina dá o texto da spec §3.3; aqui o rótulo vira o que o botão faz. */
fun faixaVista(f: Faixa?): FaixaVista? = f?.let {
    FaixaVista(
        it.texto,
        when (it.acao) {
            "Abrir Tailscale" -> AcaoFaixa.ABRIR_TAILSCALE
            "Tentar de novo" -> AcaoFaixa.TENTAR_DE_NOVO
            MaquinaCondessa.FAIXA_UPDATE.acao -> AcaoFaixa.ATUALIZAR
            else -> null
        },
    )
}

fun rotuloAcao(a: AcaoFaixa): String = when (a) {
    AcaoFaixa.ABRIR_TAILSCALE -> "Abrir Tailscale"
    AcaoFaixa.TENTAR_DE_NOVO -> "Tentar de novo"
    AcaoFaixa.ATUALIZAR -> "Atualizar"
}

const val PACOTE_TAILSCALE = "com.tailscale.ipn"
const val FRASE_INSTALE_TAILSCALE = "Instale o Tailscale."

/** R9.3: voz fora com conexão ruim; o motivo é a faixa. */
fun vozHabilitada(ui: UiEstado): Boolean = ui.conexao == Conexao.OK && !ui.bloqueioUpdate

data class FalaVista(val texto: String, val naFila: Boolean)

/** Spec §3.3: "(na fila)" ao lado da fala do Pedro; o último enfileirado aparece no lugar da fala. */
fun falaVista(ui: UiEstado, naFila: List<String>): FalaVista? = when {
    naFila.isNotEmpty() -> FalaVista(naFila.last(), true)
    ui.falaPedro.isNotBlank() -> FalaVista(ui.falaPedro, false)
    else -> null
}

/** Spec §4.3: `idle` nos 30 s depois do turno, depois `sleeping`. */
fun estadoRetrato(e: EstadoCondessa, dormiuEmMs: Long?, agoraMs: Long): EstadoRetrato = when (e) {
    EstadoCondessa.OUVINDO -> EstadoRetrato.LISTENING
    EstadoCondessa.PENSANDO -> EstadoRetrato.THINKING
    EstadoCondessa.FALANDO -> EstadoRetrato.SPEAKING
    EstadoCondessa.DORMINDO ->
        if (dormiuEmMs != null && agoraMs - dormiuEmMs < IDLE_MS) EstadoRetrato.IDLE else EstadoRetrato.SLEEPING
}

const val IDLE_MS = 30_000L

enum class DestinoPilula { TV, NOTICIAS, TAREFAS }

data class Pilula(val rotulo: String, val destino: DestinoPilula)

/**
 * Spec §3.2/§3.3. [tvs] `null` = ainda não se sabe (sem nome e sem o aviso de parear); vazia = "TV — parear".
 * [noticias] = cards novos (fonte: A4.3).
 */
fun pilulas(tvs: List<String>?, noticias: Int): List<Pilula> = listOf(
    Pilula(
        when {
            tvs == null -> "TV"
            tvs.isEmpty() -> "TV — parear"
            else -> tvs.first()
        },
        DestinoPilula.TV,
    ),
    Pilula(if (noticias > 0) "Notícias · $noticias" else "Notícias", DestinoPilula.NOTICIAS),
    Pilula("Tarefas", DestinoPilula.TAREFAS),
)

/** Dica da base (spec §3.2) e a do toque curto. */
fun dicaBase(escutaLigada: Boolean): String = if (escutaLigada) "\"CONDESSA\" OU SEGURE" else "SEGURE PARA FALAR"

const val FRASE_DICA_TOQUE = "Segure para falar, ou diga \"Condessa\"."
const val FRASE_FILA_CHEIA = "A fila está cheia; espere voltar a conexão."

/** Medidas e descrições dos botões da tela A (spec §3.2); o Compose lê daqui, CA-M5 confere. */
enum class BotaoTelaA(val ladoDp: Int, val descricao: String?) {
    FALAR(88, "Segure para falar com a Condessa"),
    TECLADO(48, "Escrever para a Condessa"),
    GAVETA(48, "Abrir o menu"),

    /** Sem descrição: o rótulo visível é o que o leitor de tela lê. */
    ACAO_FAIXA(48, null),
    PILULA(48, null),
}

/** Gesto do botão falar (R2.1). */
class GestoFalar(
    private val relogio: () -> Long,
    private val limitePx: Float,
) {
    enum class Acao { NADA, ACORDAR, SOLTAR, CANCELAR, SOLTAR_COM_DICA }

    private var desceuMs = 0L
    private var ativo = false

    fun descer(): Acao {
        desceuMs = relogio()
        ativo = true
        return Acao.ACORDAR
    }

    /** [foraPx] = o quanto o dedo está fora dos limites do botão. */
    fun mover(foraPx: Float): Acao {
        if (!ativo || foraPx <= limitePx) return Acao.NADA
        ativo = false
        return Acao.CANCELAR
    }

    fun subir(): Acao {
        if (!ativo) return Acao.NADA
        ativo = false
        return if (relogio() - desceuMs < CURTO_MS) Acao.SOLTAR_COM_DICA else Acao.SOLTAR
    }

    /** O sistema tomou o toque (rotação, gaveta): não vale como soltar. */
    fun interromper(): Acao {
        if (!ativo) return Acao.NADA
        ativo = false
        return Acao.CANCELAR
    }

    companion object {
        const val CURTO_MS = 400L
    }
}

/** Distância do ponto ([x], [y]) aos limites de um botão [largura] × [altura], 0 dentro dele. */
fun foraDoBotao(x: Float, y: Float, largura: Float, altura: Float): Float =
    max(max(-x, x - largura), max(-y, y - altura)).coerceAtLeast(0f)

/**
 * Onda (spec §3.2): 24 barras com o histórico de `nivelSaida`, decaimento de 120 ms. Parada = todas em
 * zero, e quem desenha faz a linha. Só anda enquanto [parada] é `false` (bateria).
 */
class OndaVoz(private val barras: Int = BARRAS, private val passoMs: Long = 40L) {
    val alturas = FloatArray(barras)
    private var envoltoria = 0f
    private var ultimoMs: Long? = null
    private var acumuladoMs = 0L

    val parada: Boolean get() = envoltoria == 0f && alturas.all { it == 0f }

    fun avancar(nivel: Float, agoraMs: Long) {
        val dt = (agoraMs - (ultimoMs ?: agoraMs)).coerceAtLeast(0L)
        ultimoMs = agoraMs
        val caiu = envoltoria * exp(-dt.toFloat() / DECAIMENTO_MS)
        envoltoria = max(nivel.coerceIn(0f, 1f), caiu).let { if (it < MINIMO) 0f else it }
        acumuladoMs += dt
        while (acumuladoMs >= passoMs) {
            acumuladoMs -= passoMs
            alturas.copyInto(alturas, 1, 0, barras - 1)
            alturas[0] = envoltoria
        }
    }

    /** Volta do repouso: o tempo parado não conta. */
    fun acordar() {
        ultimoMs = null
    }

    companion object {
        const val BARRAS = 24
        const val DECAIMENTO_MS = 120f
        private const val MINIMO = 0.01f
    }
}
