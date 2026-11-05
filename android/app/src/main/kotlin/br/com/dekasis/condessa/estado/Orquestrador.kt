package br.com.dekasis.condessa.estado

import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.EventoSse
import br.com.dekasis.condessa.rede.logica.FonteEventos
import br.com.dekasis.condessa.rede.logica.JsonAyanami
import br.com.dekasis.condessa.rede.logica.TurnoAceito
import br.com.dekasis.condessa.rede.logica.TurnoFim
import br.com.dekasis.condessa.voz.android.EventoVoz
import br.com.dekasis.condessa.voz.android.PipelineVoz
import br.com.dekasis.condessa.voz.android.RotaAudio
import br.com.dekasis.condessa.voz.logica.Gatilho
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * Liga [PipelineVoz], [ClienteAyanami] e [FonteEventos] à [MaquinaCondessa] (spec §2, §5.3). Toda a
 * lógica roda em [escopo], que deve ter uma thread só (`Dispatchers.Main.immediate`); as chamadas
 * públicas também vêm dela. O SSE só corre entre [aoVisivel] e [aoFundo] (RNF-C9). dono: A4.1.
 */
class Orquestrador(
    private val maquina: MaquinaCondessa,
    private val voz: PipelineVoz,
    private val cliente: ClienteAyanami,
    private val fonte: FonteEventos,
    val medicoes: AnelMedicoes,
    private val escopo: CoroutineScope,
    private val cabecalhos: () -> Map<String, String>,
    private val vozEmTexto: () -> Boolean,
    private val rota: () -> RotaAudio.Saida = { RotaAudio.Saida.ALTO_FALANTE },
    private val refinar: (ErroAyanami) -> ErroAyanami = { it },
    private val relogio: () -> Long = System::currentTimeMillis,
    private val tiqueMs: Long = 250L,
) {
    private val _outros = MutableSharedFlow<EventoSse>(extraBufferCapacity = 16, onBufferOverflow = BufferOverflow.DROP_OLDEST)

    /** `confirma`, `estado` e `evento` já sem repetidos, para quem cuida do cartão, da TV e do push. */
    val outros: SharedFlow<EventoSse> = _outros.asSharedFlow()

    private var iniciado = false
    private var sse: Job? = null
    private var ultimoId: String? = null
    private val vistos = LinkedHashSet<String>()

    /** `turno.*` que chegou antes do `202`: sem isso, a corrida com o POST perderia o evento. */
    private val pendentes = ArrayList<EventoSse>()

    // Do turno em curso.
    private var soltarMs: Long? = null
    private var querAudio = false
    private var pediuAudio = false
    private var tocando = false
    private var marcouTexto = false

    /** Coleta da voz e prazos da máquina; o tique só anda com turno aberto (bateria). */
    fun iniciar() {
        if (iniciado) return
        iniciado = true
        escopo.launch { voz.eventos.collect(::aoEventoVoz) }
        escopo.launch {
            maquina.estado.map { it.turno != null }.distinctUntilChanged().collectLatest { aberto ->
                while (aberto) {
                    delay(tiqueMs)
                    aplicar(Evento.Tique(relogio()))
                }
            }
        }
    }

    fun aoVisivel() {
        if (sse?.isActive == true) return
        sse = escopo.launch {
            try {
                fonte.eventos(ultimoId).collect(::aoEventoSse)
            } catch (_: ErroAyanami) {
                // 401: a próxima chamada da ApiAyanami apaga o token e emite IrParaParear (A1.2).
            }
        }
    }

    fun aoFundo() {
        sse?.cancel()
        sse = null
    }

    /** Segurar, wake, botão BT ou VOICE_COMMAND. Em `PENSANDO`/`OUVINDO`/bloqueio não faz nada. */
    fun acordar(gatilho: Gatilho) {
        if (!abrirTurno(gatilho)) return
        escopo.launch { gravarEEnviar(gatilho) }
    }

    fun soltar() {
        soltarMs = soltarMs ?: relogio()
        voz.soltar()
    }

    fun cancelar() = voz.cancelar()

    /** Turno de texto; `false` se ela não pode ouvir agora (a fila de texto é de quem chama). */
    fun enviarTexto(texto: String): Boolean {
        if (!abrirTurno(Gatilho.TEXTO)) return false
        soltarMs = relogio()
        querAudio = vozEmTexto()
        aplicar(Evento.Soltar)
        escopo.launch {
            enviar { cliente.turnoTexto(texto) }?.let { aplicar(Evento.Ouvido(it, texto)) }
            reprocessarPendentes()
        }
        return true
    }

    private fun abrirTurno(gatilho: Gatilho): Boolean {
        val antes = maquina.estado.value.condessa
        aplicar(Evento.Acordar(gatilho))
        if (antes == EstadoCondessa.OUVINDO || maquina.estado.value.condessa != EstadoCondessa.OUVINDO) return false
        if (antes == EstadoCondessa.FALANDO) { // barge-in
            voz.pararFala()
            tocando = false
        }
        pendentes.clear()
        soltarMs = null
        return true
    }

    private suspend fun gravarEEnviar(gatilho: Gatilho) {
        val ogg = try {
            voz.gravarTurno(gatilho, rota())
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            aplicar(Evento.Erro(FRASE_MICROFONE))
            return
        }
        if (ogg == null) { // < 400 ms, cancelado ou 5 s sem fala
            aplicar(Evento.Cancelar)
            return
        }
        soltarMs = soltarMs ?: relogio()
        querAudio = true
        aplicar(Evento.Soltar)
        enviar { cliente.turnoAudio(ogg) }
        reprocessarPendentes()
    }

    /** O `POST`; devolve o turno aceito, ou `null` depois de levar a frase de erro à máquina. */
    private suspend fun enviar(post: suspend () -> TurnoAceito): String? {
        val aceito = try {
            post()
        } catch (e: CancellationException) {
            throw e
        } catch (e: ErroAyanami) {
            aplicar(Evento.Erro(refinar(e).frase))
            return null
        } catch (_: Exception) {
            aplicar(Evento.Erro(MaquinaCondessa.NAO_RESPONDEU))
            return null
        }
        medicoes.registrar(aceito.turno, Marco.SOLTAR, soltarMs ?: relogio())
        medicoes.registrar(aceito.turno, Marco.ACEITO, relogio())
        pediuAudio = false
        marcouTexto = false
        aplicar(Evento.Aceito(aceito.turno, modoDe(aceito.modo)))
        return aceito.turno
    }

    private fun reprocessarPendentes() {
        val fila = pendentes.toList()
        pendentes.clear()
        fila.forEach(::despacharTurno)
    }

    private fun aoEventoVoz(e: EventoVoz) {
        when (e) {
            EventoVoz.WakeDetectado -> acordar(Gatilho.WAKE)
            EventoVoz.FimDeFala -> soltarMs = soltarMs ?: relogio() // o `Soltar` sai quando `gravarTurno` devolve
            EventoVoz.Cancelado -> Unit // `gravarTurno` devolve null
            EventoVoz.AudioComecou -> {
                val s = maquina.estado.value
                if (s.condessa == EstadoCondessa.PENSANDO && s.turno != null) {
                    medicoes.registrar(s.turno, Marco.AUDIO, relogio())
                }
                aplicar(Evento.AudioComecou)
            }
            EventoVoz.AudioAcabou -> {
                tocando = false
                aplicar(Evento.AudioAcabou)
            }
        }
    }

    private fun aoEventoSse(ev: EventoSse) {
        ev.id?.let { id ->
            if (!vistos.add(id)) return
            if (vistos.size > MAX_IDS) vistos.remove(vistos.first())
            ultimoId = id
        }
        when (ev.nome) {
            "turno.ouvido", "turno.texto", "turno.fim" -> {
                val s = maquina.estado.value
                if (s.condessa == EstadoCondessa.PENSANDO && s.turno == null) {
                    if (pendentes.size < MAX_PENDENTES) pendentes += ev
                } else {
                    despacharTurno(ev)
                }
            }
            "ping" -> Unit
            else -> _outros.tryEmit(ev)
        }
    }

    private fun despacharTurno(ev: EventoSse) {
        try {
            when (ev.nome) {
                "turno.ouvido" -> aoOuvido(ev.dados)
                "turno.texto" -> aoTexto(ev.dados)
                "turno.fim" -> aoFim(JsonAyanami.decodeFromString(TurnoFim.serializer(), ev.dados))
            }
        } catch (_: IllegalArgumentException) {
            // `data` malformado (SerializationException é IllegalArgumentException): evento perdido, o prazo de 50 s cobre.
        }
    }

    private fun aoOuvido(dados: String) {
        val (turno, texto) = turnoETexto(dados)
        aplicar(Evento.Ouvido(turno, texto))
    }

    private fun aoTexto(dados: String) {
        val (turno, texto) = turnoETexto(dados)
        val s = maquina.estado.value
        if (turno != s.turno) return
        if (!marcouTexto) {
            marcouTexto = true
            medicoes.registrar(turno, Marco.TEXTO, relogio())
        }
        aplicar(Evento.Texto(turno, texto))
        if (querAudio && s.modo == Modo.PC) tocar(turno) // spec §5.3: no PC o áudio já pode estar saindo
    }

    private fun aoFim(fim: TurnoFim) {
        val s = maquina.estado.value
        if (fim.turno != s.turno) return
        if (fim.ouvido.isNotBlank() && s.falaPedro.isBlank()) aplicar(Evento.Ouvido(fim.turno, fim.ouvido))
        if (fim.texto.isNotBlank()) aplicar(Evento.Texto(fim.turno, fim.texto))
        if (querAudio && (fim.audio || (s.modo == Modo.PC && fim.ok))) tocar(fim.turno)
        // Para a máquina só há áudio se ele foi pedido: turno de texto sem `voz_em_texto` termina aqui.
        aplicar(Evento.Fim(fim.turno, fim.ok, pediuAudio, fim.erro))
    }

    private fun tocar(turno: String) {
        if (pediuAudio) return
        pediuAudio = true
        tocando = true
        voz.tocar(cliente.urlAudio(turno), cabecalhos())
    }

    /** Toda ida à máquina: se ela dormiu com o player ligado (50 s, erro), a fala para junto. */
    private fun aplicar(e: Evento) {
        maquina.tratar(e)
        if (tocando && maquina.estado.value.condessa == EstadoCondessa.DORMINDO) {
            tocando = false
            voz.pararFala()
        }
    }

    private fun turnoETexto(dados: String): Pair<String, String> {
        val o = JsonAyanami.parseToJsonElement(dados).jsonObject
        val turno = o["turno"]?.jsonPrimitive?.content ?: throw IllegalArgumentException("sem turno")
        return turno to (o["texto"]?.jsonPrimitive?.content ?: "")
    }

    private fun modoDe(modo: String): Modo = when (modo) {
        "pc" -> Modo.PC
        "nuvem" -> Modo.NUVEM
        else -> Modo.DESCONHECIDO
    }

    private companion object {
        const val MAX_IDS = 200
        const val MAX_PENDENTES = 16
        const val FRASE_MICROFONE = "Não consegui usar o microfone."
    }
}
