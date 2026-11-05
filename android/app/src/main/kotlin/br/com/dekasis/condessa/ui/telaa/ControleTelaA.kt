package br.com.dekasis.condessa.ui.telaa

import br.com.dekasis.condessa.estado.EstadoCondessa
import br.com.dekasis.condessa.estado.Evento
import br.com.dekasis.condessa.estado.MaquinaCondessa
import br.com.dekasis.condessa.estado.UiEstado
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.voz.android.RotaAudio
import br.com.dekasis.condessa.voz.logica.Gatilho
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

/** O `Orquestrador` visto da tela; a classe é final e aqui só importa isto. */
interface PortaTurnos {
    fun iniciar()
    fun aoVisivel()
    fun aoFundo()
    fun acordar(gatilho: Gatilho)
    fun soltar()
    fun cancelar()
    fun enviarTexto(texto: String): Boolean
}

/** A `RotaAudio` vista da tela. */
interface PortaRota {
    suspend fun ligar(): RotaAudio.Saida
    fun soltar()
}

/**
 * Cola da tela A (spec §3.3, §5.4): leva conexão e bloqueio à máquina, prende e solta a rota de áudio,
 * espelha `FALANDO` na sessão de mídia, decide a escuta e cuida da [FilaTexto]. Toda chamada vem de
 * [escopo], de uma thread só (`Dispatchers.Main.immediate`). Vive no `Grafo`: o botão do fone chega com a
 * tela fechada. dono: A4.2.
 */
class ControleTelaA(
    private val maquina: MaquinaCondessa,
    private val turnos: PortaTurnos,
    private val rota: PortaRota,
    private val fila: FilaTexto,
    private val conexao: StateFlow<Conexao>,
    private val bloqueio: StateFlow<Boolean>,
    private val escopo: CoroutineScope,
    private val relogio: () -> Long,
    private val marcarFalando: (Boolean) -> Unit,
    private val ligarEscuta: (Boolean) -> Unit,
    private val querEscuta: () -> Boolean,
    private val verificar: suspend () -> Unit,
    private val aoAbrir: suspend () -> Unit = {},
    private val pareado: () -> Boolean = { true },
    /** Liga o `NetworkCallback` (R9.2) e devolve quem desliga. */
    private val vigiarRede: () -> () -> Unit = { {} },
    private val dormir: suspend (Long) -> Unit = { delay(it) },
) {
    enum class ResultadoTexto { ENVIADO, NA_FILA, FILA_CHEIA }

    private val _naFila = MutableStateFlow<List<String>>(emptyList())
    val naFila: StateFlow<List<String>> = _naFila.asStateFlow()

    private val _dica = MutableStateFlow<String?>(null)

    /** Frase passageira na base: motivo da voz fora, fila cheia, dica do toque. */
    val dica: StateFlow<String?> = _dica.asStateFlow()

    private val _dormiuEmMs = MutableStateFlow<Long?>(null)
    val dormiuEmMs: StateFlow<Long?> = _dormiuEmMs.asStateFlow()

    /** O `Orquestrador` pede de forma síncrona a saída presa pelo último `ligar`. */
    var saidaAtual = RotaAudio.Saida.ALTO_FALANTE
        private set

    private var iniciado = false
    private var visivel = false
    private var vigia: Job? = null
    private var pararRede: (() -> Unit)? = null
    private var enviandoTexto = false
    private var ligando = false
    private var desistiu = false
    private var rotaPresa = false
    private var escutaPedida: Boolean? = null
    private var anterior = EstadoCondessa.DORMINDO

    fun iniciar() {
        if (iniciado) return
        iniciado = true
        turnos.iniciar()
        escopo.launch {
            conexao.collect {
                maquina.tratar(Evento.MudouConexao(it))
                reverEscuta()
            }
        }
        escopo.launch { bloqueio.collect { maquina.tratar(Evento.Bloqueio(it)) } }
        escopo.launch { maquina.estado.collect(::aoEstado) }
    }

    /** `ON_START`: SSE, `/saude` a cada 30 s (R9.2) e o que se confere ao abrir. Idempotente. */
    fun aoVisivel() {
        visivel = true
        reverEscuta()
        if (!pareado()) return
        turnos.aoVisivel()
        if (vigia?.isActive == true) return
        pararRede = vigiarRede()
        vigia = escopo.launch {
            launch { aoAbrir() }
            while (true) {
                verificar()
                publicarFila()
                dormir(PERIODO_MS)
            }
        }
    }

    /** `ON_STOP`. */
    fun aoFundo() {
        visivel = false
        vigia?.cancel()
        vigia = null
        pararRede?.invoke()
        pararRede = null
        turnos.aoFundo()
        reverEscuta()
    }

    /** Permissão do microfone ou modelos do wake mudaram. */
    fun reverEscuta() {
        val ligada = visivel && querEscuta() && conexao.value == Conexao.OK
        if (ligada == escutaPedida) return
        escutaPedida = ligada
        ligarEscuta(ligada)
    }

    /** Faixa "Tentar de novo". */
    fun tentarDeNovo() {
        escopo.launch { verificar() }
    }

    /** Segurar, botão do fone, `VOICE_COMMAND`. A rota sobe antes da gravação (spec §5.4). */
    fun acordar(gatilho: Gatilho) {
        val s = maquina.estado.value
        when {
            s.bloqueioUpdate -> turnos.acordar(gatilho) // a máquina recusa e põe a faixa (R8.4)
            s.conexao != Conexao.OK -> _dica.value = s.faixa?.texto
            s.condessa == EstadoCondessa.PENSANDO || s.condessa == EstadoCondessa.OUVINDO || ligando -> Unit
            else -> subirRotaEAcordar(gatilho)
        }
    }

    private fun subirRotaEAcordar(gatilho: Gatilho) {
        ligando = true
        desistiu = false
        escopo.launch {
            prenderRota()
            ligando = false
            // Soltou enquanto o SCO subia (até 2 s): era um toque curto, nada para gravar.
            if (desistiu) soltarRotaSeDormindo() else turnos.acordar(gatilho)
        }
    }

    private suspend fun prenderRota() {
        saidaAtual = rota.ligar()
        rotaPresa = true
    }

    private fun soltarRotaSeDormindo() {
        if (maquina.estado.value.condessa != EstadoCondessa.DORMINDO) return
        if (rotaPresa) rota.soltar()
        rotaPresa = false
        saidaAtual = RotaAudio.Saida.ALTO_FALANTE
    }

    /** Só com ela ouvindo: soltar o botão com a voz fora ou fim de fala já visto não é turno novo. */
    fun soltar() {
        if (ligando) desistiu = true else if (maquina.estado.value.condessa == EstadoCondessa.OUVINDO) turnos.soltar()
    }

    fun cancelar() {
        if (ligando) desistiu = true else if (maquina.estado.value.condessa == EstadoCondessa.OUVINDO) turnos.cancelar()
    }

    /** Sem conexão ou com ela ocupada, vai à fila (R9.3). */
    fun enviarTexto(texto: String): ResultadoTexto {
        val s = maquina.estado.value
        if (s.conexao == Conexao.OK && fila.pendentes().isEmpty() && mandarTexto(texto)) return ResultadoTexto.ENVIADO
        // Bloqueado por update a máquina já mostra a faixa; a fila espera a atualização.
        val entrou = fila.adicionar(texto)
        publicarFila()
        if (!entrou) _dica.value = FRASE_FILA_CHEIA
        return if (entrou) ResultadoTexto.NA_FILA else ResultadoTexto.FILA_CHEIA
    }

    /** `OUVINDO` passa num instante no turno de texto, que não usa microfone nem rota. */
    private fun mandarTexto(texto: String): Boolean {
        enviandoTexto = true
        try {
            return turnos.enviarTexto(texto)
        } finally {
            enviandoTexto = false
        }
    }

    fun dizer(frase: String?) {
        _dica.value = frase
    }

    private fun aoEstado(s: UiEstado) {
        val antes = anterior
        anterior = s.condessa
        marcarFalando(s.condessa == EstadoCondessa.FALANDO)
        if (antes != s.condessa) {
            if (s.condessa == EstadoCondessa.DORMINDO) {
                _dormiuEmMs.value = relogio()
                soltarRotaSeDormindo()
            }
            // Wake word: o `Orquestrador` acorda sozinho; a rota sobe com o turno já aberto.
            if (s.condessa == EstadoCondessa.OUVINDO && !rotaPresa && !enviandoTexto) {
                escopo.launch {
                    prenderRota()
                    soltarRotaSeDormindo()
                }
            }
        }
        drenar(s)
    }

    /** Spec §3.3: sai um por vez, em ordem, com `OK` e ela livre. */
    private fun drenar(s: UiEstado) {
        if (s.conexao != Conexao.OK || s.bloqueioUpdate || s.condessa != EstadoCondessa.DORMINDO) {
            publicarFila()
            return
        }
        val proximo = fila.primeiro()
        if (proximo != null && mandarTexto(proximo)) fila.removerPrimeiro()
        publicarFila()
    }

    private fun publicarFila() {
        _naFila.value = fila.pendentes()
    }

    companion object {
        const val PERIODO_MS = 30_000L
    }
}
