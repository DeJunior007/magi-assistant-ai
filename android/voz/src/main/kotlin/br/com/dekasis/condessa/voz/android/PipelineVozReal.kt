package br.com.dekasis.condessa.voz.android

import android.os.SystemClock
import br.com.dekasis.condessa.voz.logica.DetectorWake
import br.com.dekasis.condessa.voz.logica.FimGravacao
import br.com.dekasis.condessa.voz.logica.Gatilho
import br.com.dekasis.condessa.voz.logica.Nivel
import br.com.dekasis.condessa.voz.logica.RegrasGravacao
import br.com.dekasis.condessa.voz.logica.WakeSpotter
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.launch
import kotlin.coroutines.CoroutineContext

/**
 * [PipelineVoz] de verdade (spec §5.1–§5.3, design §4). O microfone só abre enquanto houver
 * escuta de wake word ligada ([ligarEscuta], tela A em `RESUMED` ou o FGS do R2.4 — quem liga é o
 * `:app`), uma gravação de turno ([gravarTurno]) ou um disparo esperando a gravação; sem nada disso
 * o leitor fecha o [microfone] (R2.5, CA-M19). Um leitor só, em [io], lê blocos de 80 ms:
 * gravando → [RegrasGravacao] + [CodificadorTurno]; disparo → guarda os blocos (até
 * [ESPERA_DISPARO_MS]) para a gravação `WAKE` que o orquestrador pede ao ver `WakeDetectado`;
 * escuta → [WakeSpotter] (limiar 0,9 e eco ligado enquanto toca a fala).
 *
 * Eventos: `WakeDetectado` (com bip), `FimDeFala` (silêncio ou 15 s: o orquestrador manda `Soltar`),
 * `Cancelado` (5 s sem fala), `AudioComecou`/`AudioAcabou`. [soltar]/[cancelar] vêm do app e não
 * geram evento. Bip no começo por `BOTAO_BT`/`VOICE_COMMAND`/wake e no fim sem as mãos (R2.6).
 * A `rota` de [gravarTurno] é da A3.3 (`RotaAudio` liga o fone antes de chamar). dono: A3.2.
 */
class PipelineVozReal(
    private val microfone: Microfone,
    private val saida: SaidaFala,
    private val bip: Bipe,
    private val novoCodificador: () -> CodificadorTurno,
    /** `null` = sem `modelos.zip` (escuta fica desligada; o `:app` mostra "baixe a arte e a voz"). */
    private val detector: () -> DetectorWake?,
    private val escopo: CoroutineScope,
    private val io: CoroutineContext = Dispatchers.IO,
    private val relogio: () -> Long = { SystemClock.elapsedRealtime() },
) : PipelineVoz {
    private class Gravacao(
        val regras: RegrasGravacao,
        val codificador: CodificadorTurno,
        val resultado: CompletableDeferred<ByteArray?> = CompletableDeferred(),
    ) {
        /** Sob a trava: só um [concluir] fecha o codificador. */
        var concluida = false
    }

    private val _eventos = MutableSharedFlow<EventoVoz>(extraBufferCapacity = 16)
    override val eventos: SharedFlow<EventoVoz> = _eventos.asSharedFlow()
    override val nivelSaida: StateFlow<Float> get() = saida.nivel

    private val trava = Any()
    private var escuta = false
    private var falando = false
    private var spotter: WakeSpotter? = null
    private var detectorAtual: DetectorWake? = null
    private var gravacao: Gravacao? = null
    private var posDisparo: ArrayDeque<Pair<Long, ShortArray>>? = null
    private var disparoMs = 0L
    private var leitor: Job? = null

    /** A última [ligarEscuta] não achou os modelos. */
    @Volatile
    var semModelos = false
        private set

    override fun ligarEscuta(ligada: Boolean) {
        synchronized(trava) {
            if (ligada && spotter == null) {
                val d = detector()
                semModelos = d == null
                if (d == null) return
                detectorAtual = d
                spotter = WakeSpotter(d).also { it.limiar = limiarAtual() }
            }
            if (escuta && !ligada) {
                spotter?.reiniciar()
                posDisparo = null
            }
            escuta = ligada
        }
        garantirLeitor()
    }

    override suspend fun gravarTurno(origem: Gatilho, rota: RotaAudio.Saida): ByteArray? {
        val codificador = try {
            novoCodificador()
        } catch (_: Exception) {
            _eventos.tryEmit(EventoVoz.Cancelado)
            return null
        }
        val agora = relogio()
        val g: Gravacao
        val anterior: Gravacao?
        synchronized(trava) {
            anterior = gravacao
            val fila = if (origem == Gatilho.WAKE) posDisparo else null
            posDisparo = null
            g = Gravacao(RegrasGravacao(origem, if (fila != null) disparoMs else agora), codificador)
            fila?.forEach { (ms, b) -> alimentar(g, b, ms) }
            gravacao = g
        }
        anterior?.let { a -> concluir(a, synchronized(trava) { a.regras.cancelar(agora) }) }
        if (origem == Gatilho.BOTAO_BT || origem == Gatilho.VOICE_COMMAND) bip.tocar()
        garantirLeitor()
        try {
            return g.resultado.await()
        } catch (e: CancellationException) {
            concluir(g, synchronized(trava) { g.regras.cancelar(relogio()) })
            throw e
        }
    }

    override fun soltar() = encerrarDeFora { it.soltar(relogio()) }

    override fun cancelar() {
        synchronized(trava) { posDisparo = null }
        encerrarDeFora { it.cancelar(relogio()) }
    }

    override fun tocar(url: String, cabecalhos: Map<String, String>) {
        saida.tocar(
            url,
            cabecalhos,
            object : SaidaFala.Ouvinte {
                override fun comecou() {
                    mudarFala(true)
                    _eventos.tryEmit(EventoVoz.AudioComecou)
                }

                override fun acabou() {
                    mudarFala(false)
                    _eventos.tryEmit(EventoVoz.AudioAcabou)
                }
            },
        )
    }

    override fun pararFala() {
        saida.parar()
        mudarFala(false)
    }

    /** Fecha tudo (o `:app` chama no `onDestroy`). */
    fun liberar() {
        synchronized(trava) {
            escuta = false
            posDisparo = null
            leitor?.cancel()
        }
        cancelar()
        saida.parar()
        (detectorAtual as? AutoCloseable)?.close()
        detectorAtual = null
        spotter = null
    }

    private fun mudarFala(ligada: Boolean) {
        synchronized(trava) {
            falando = ligada
            spotter?.limiar = limiarAtual()
            if (leitor != null) microfone.eco(ligada)
        }
    }

    private fun limiarAtual() = if (falando) WakeSpotter.LIMIAR_FALANDO else WakeSpotter.LIMIAR

    private fun precisaMicrofone() = escuta || gravacao != null || posDisparo != null

    private fun garantirLeitor() {
        synchronized(trava) {
            if (!precisaMicrofone() || leitor != null) return
            leitor = escopo.launch(io) { ler() }
        }
    }

    private suspend fun ler() {
        val eu = synchronized(trava) { leitor }
        try {
            if (!microfone.abrir()) {
                falharMicrofone()
                return
            }
            synchronized(trava) { microfone.eco(falando) }
            val bloco = ShortArray(Nivel.AMOSTRAS_BLOCO)
            while (true) {
                synchronized(trava) { if (!precisaMicrofone()) return }
                val n = microfone.ler(bloco)
                if (n <= 0) {
                    falharMicrofone()
                    return
                }
                processar(bloco.copyOf(n), relogio())
            }
        } finally {
            synchronized(trava) {
                microfone.fechar()
                if (leitor === eu) leitor = null
            }
            garantirLeitor()
        }
    }

    private fun falharMicrofone() {
        val g = synchronized(trava) {
            escuta = false
            posDisparo = null
            gravacao?.also { it.regras.cancelar(relogio()) }
        }
        g?.let { concluir(it, FimGravacao.CANCELADO) }
    }

    private fun processar(pcm: ShortArray, agora: Long) {
        var acordou = false
        var fim: Pair<Gravacao, FimGravacao>? = null
        synchronized(trava) {
            val g = gravacao
            val fila = posDisparo
            when {
                g != null -> alimentar(g, pcm, agora)?.let { fim = g to it }
                fila != null -> if (agora - disparoMs > ESPERA_DISPARO_MS) posDisparo = null else fila.addLast(agora to pcm)
                escuta -> if (spotter?.alimentar(pcm, agora) != null) {
                    acordou = true
                    disparoMs = agora
                    posDisparo = ArrayDeque()
                }
            }
        }
        if (acordou) {
            bip.tocar()
            _eventos.tryEmit(EventoVoz.WakeDetectado)
        }
        fim?.let { (g, f) -> concluir(g, f) }
    }

    /** Sob a [trava]. */
    private fun alimentar(g: Gravacao, pcm: ShortArray, agora: Long): FimGravacao? {
        val coube = g.codificador.alimentar(pcm)
        return g.regras.bloco(pcm, agora) ?: if (!coube) g.regras.soltar(agora) else null
    }

    private fun encerrarDeFora(acao: (RegrasGravacao) -> FimGravacao) {
        val (g, f) = synchronized(trava) {
            val g = gravacao ?: return
            g to acao(g.regras)
        }
        escopo.launch(io) { concluir(g, f) }
    }

    private fun concluir(g: Gravacao, fim: FimGravacao) {
        synchronized(trava) {
            if (g.concluida) return
            g.concluida = true
            if (gravacao === g) {
                gravacao = null
                spotter?.reiniciar()
            }
        }
        val audio = if (g.regras.aproveitar()) {
            runCatching { g.codificador.fechar() }.getOrNull()
        } else {
            g.codificador.descartar()
            null
        }
        g.resultado.complete(audio)
        when (fim) {
            FimGravacao.SILENCIO, FimGravacao.LIMITE -> _eventos.tryEmit(EventoVoz.FimDeFala)
            FimGravacao.SEM_FALA -> _eventos.tryEmit(EventoVoz.Cancelado)
            else -> Unit
        }
        if (g.regras.semMaos && fim != FimGravacao.CANCELADO) bip.tocar()
    }

    companion object {
        /** Quanto o disparo espera o `gravarTurno(WAKE)` antes de soltar o microfone. */
        const val ESPERA_DISPARO_MS = 2_000L
    }
}
