package br.com.dekasis.condessa.estado

import br.com.dekasis.condessa.rede.logica.AcaoPedido
import br.com.dekasis.condessa.rede.logica.AcaoResultado
import br.com.dekasis.condessa.rede.logica.Card
import br.com.dekasis.condessa.rede.logica.CasaEstado
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.EventoSse
import br.com.dekasis.condessa.rede.logica.FonteEventos
import br.com.dekasis.condessa.rede.logica.Pareado
import br.com.dekasis.condessa.rede.logica.Preferencias
import br.com.dekasis.condessa.rede.logica.RetratoVersao
import br.com.dekasis.condessa.rede.logica.Saude
import br.com.dekasis.condessa.rede.logica.TarefaOut
import br.com.dekasis.condessa.rede.logica.TurnoAceito
import br.com.dekasis.condessa.rede.logica.VersaoApp
import br.com.dekasis.condessa.voz.android.EventoVoz
import br.com.dekasis.condessa.voz.android.PipelineVoz
import br.com.dekasis.condessa.voz.android.RotaAudio
import br.com.dekasis.condessa.voz.logica.Gatilho
import java.io.File
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

private const val TOKEN = "ayn_celular_FALSOfalsoFALSOfalso"
private const val T1 = "01JTURNO0000000000000000AA"
private val OGG = "OggS".toByteArray()

/** CA-M18 em JVM puro: `ClienteAyanami`, `FonteEventos` e `PipelineVoz` falsos (ver *Sobras*). */
@OptIn(ExperimentalCoroutinesApi::class)
class OrquestradorTest {
    private class VozFalsa : PipelineVoz {
        override val nivelSaida: StateFlow<Float> = MutableStateFlow(0f)
        val fluxo = MutableSharedFlow<EventoVoz>(extraBufferCapacity = 16)
        override val eventos: SharedFlow<EventoVoz> = fluxo
        val gravacoes = ArrayList<Gatilho>()
        var gravacao = CompletableDeferred<ByteArray?>()
        val tocados = ArrayList<Pair<String, Map<String, String>>>()
        var soltou = 0
        var cancelou = 0
        var parou = 0
        override fun ligarEscuta(ligada: Boolean) = Unit
        override suspend fun gravarTurno(origem: Gatilho, rota: RotaAudio.Saida): ByteArray? {
            gravacoes += origem
            return gravacao.await()
        }
        override fun soltar() { soltou++ }
        override fun cancelar() { cancelou++ }
        override fun tocar(url: String, cabecalhos: Map<String, String>) { tocados += url to cabecalhos }
        override fun pararFala() { parou++ }
    }

    private class AyanamiFake : ClienteAyanami {
        val audios = ArrayList<ByteArray>()
        val textos = ArrayList<String>()
        var aceito = TurnoAceito(T1, "pc")
        var falha: Exception? = null
        var portao: CompletableDeferred<Unit>? = null
        private suspend fun responder(): TurnoAceito {
            portao?.await()
            falha?.let { throw it }
            return aceito
        }
        override suspend fun turnoTexto(texto: String): TurnoAceito { textos += texto; return responder() }
        override suspend fun turnoAudio(ogg: ByteArray): TurnoAceito { audios += ogg; return responder() }
        override fun urlAudio(turno: String) = "https://ayanami.exemplo.ts.net/v1/turno/$turno/audio"
        override suspend fun saude(): Saude = error("fora do orquestrador")
        override suspend fun trocarCodigo(base: String, codigo: String, nome: String): Pareado = error("fora do orquestrador")
        override suspend fun confirmar(pedido: String, resposta: Boolean): Unit = error("fora do orquestrador")
        override suspend fun casaEstado(): CasaEstado = error("fora do orquestrador")
        override suspend fun casaAcao(tv: String?, pedido: AcaoPedido): AcaoResultado = error("fora do orquestrador")
        override suspend fun feed(antes: String?, n: Int): List<Card> = error("fora do orquestrador")
        override suspend fun tarefas(estado: String?): List<TarefaOut> = error("fora do orquestrador")
        override suspend fun cancelarTarefa(id: String): Unit = error("fora do orquestrador")
        override suspend fun servidor(): JsonObject = error("fora do orquestrador")
        override suspend fun preferencias(p: Preferencias): Unit = error("fora do orquestrador")
        override suspend fun sair(): Unit = error("fora do orquestrador")
        override suspend fun assinarPush(endpoint: String, p256dh: String, auth: String): Unit = error("fora do orquestrador")
        override suspend fun appVersao(): VersaoApp? = error("fora do orquestrador")
        override suspend fun baixarApk(destino: File, aPartirDe: Long): Long = error("fora do orquestrador")
        override suspend fun retratoVersao(): RetratoVersao? = error("fora do orquestrador")
        override suspend fun baixarRetrato(lado: Int, destino: File, aPartirDe: Long): Long = error("fora do orquestrador")
        override suspend fun baixarModelos(destino: File): Long = error("fora do orquestrador")
    }

    private class FonteFalsa : FonteEventos {
        val fluxo = MutableSharedFlow<EventoSse>(extraBufferCapacity = 32)
        val pedidos = ArrayList<String?>()
        override fun eventos(ultimoId: String?): Flow<EventoSse> {
            pedidos += ultimoId
            return fluxo
        }
    }

    private inner class Cena(val ts: TestScope, vozEmTexto: Boolean = false, refinar: (ErroAyanami) -> ErroAyanami = { it }) {
        val voz = VozFalsa()
        val api = AyanamiFake()
        val fonte = FonteFalsa()
        val relogio: () -> Long = { ts.testScheduler.currentTime }
        val maquina = MaquinaCondessa(relogio)
        val anel = AnelMedicoes()
        val o = Orquestrador(
            maquina, voz, api, fonte, anel, ts.backgroundScope,
            cabecalhos = { mapOf("Authorization" to "Bearer $TOKEN") },
            vozEmTexto = { vozEmTexto },
            refinar = refinar,
            relogio = relogio,
        ).also {
            it.iniciar()
            it.aoVisivel()
            ts.runCurrent()
        }
        val estado get() = maquina.estado.value

        fun sse(nome: String, dados: String, id: String? = null) {
            fonte.fluxo.tryEmit(EventoSse(nome, id, dados))
            ts.runCurrent()
        }
        fun vozDiz(e: EventoVoz) {
            voz.fluxo.tryEmit(e)
            ts.runCurrent()
        }
        fun ouvido(texto: String, turno: String = T1, id: String? = null) = sse("turno.ouvido", """{"turno":"$turno","texto":"$texto"}""", id)
        fun texto(texto: String, turno: String = T1, id: String? = null) = sse("turno.texto", """{"turno":"$turno","texto":"$texto"}""", id)
        fun fim(texto: String, audio: Boolean, turno: String = T1, ok: Boolean = true, ouvido: String = "", erro: String? = null) = sse(
            "turno.fim",
            """{"turno":"$turno","ok":$ok,"texto":"$texto","fala":"$texto","audio":$audio,"ouvido":"$ouvido",""" +
                """"erro":${erro?.let { "\"$it\"" } ?: "null"},"novidade":1}""",
        )
        /** Segurar, soltar e o `202`. */
        fun turnoDeVoz() {
            o.acordar(Gatilho.SEGURAR)
            ts.runCurrent()
            o.soltar()
            voz.gravacao.complete(OGG)
            ts.runCurrent()
        }
    }

    @Test
    fun fluxoCompletoDeVoz() = runTest {
        val c = Cena(this)
        c.o.acordar(Gatilho.SEGURAR)
        runCurrent()
        assertEquals(EstadoCondessa.OUVINDO, c.estado.condessa)
        assertEquals(listOf(Gatilho.SEGURAR), c.voz.gravacoes)

        advanceTimeBy(2_000)
        c.o.soltar()
        assertEquals(1, c.voz.soltou)
        c.voz.gravacao.complete(OGG)
        runCurrent()
        assertTrue(c.api.audios.single().contentEquals(OGG))
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
        assertEquals(T1, c.estado.turno)
        assertEquals(Modo.PC, c.estado.modo)

        c.ouvido("oi condessa")
        assertEquals("oi condessa", c.estado.falaPedro)
        c.texto("Oi, Pedro.")
        assertEquals("Oi, Pedro.", c.estado.legenda)
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
        // Modo PC: o áudio é pedido já no turno.texto, com o token só no cabeçalho.
        val (url, cabecalhos) = c.voz.tocados.single()
        assertEquals("https://ayanami.exemplo.ts.net/v1/turno/$T1/audio", url)
        assertEquals("Bearer $TOKEN", cabecalhos["Authorization"])

        c.vozDiz(EventoVoz.AudioComecou)
        assertEquals(EstadoCondessa.FALANDO, c.estado.condessa)
        c.fim("Oi, Pedro.", audio = true)
        assertEquals(EstadoCondessa.FALANDO, c.estado.condessa)
        assertEquals(1, c.voz.tocados.size)

        c.vozDiz(EventoVoz.AudioAcabou)
        assertEquals(EstadoCondessa.FALANDO, c.estado.condessa)
        advanceTimeBy(1_750)
        runCurrent()
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals("Oi, Pedro.", c.estado.legenda)
        assertEquals(0, c.voz.parou)
    }

    @Test
    fun turnoDeTextoSemVozNaoPedeAudio() = runTest {
        val c = Cena(this, vozEmTexto = false)
        assertTrue(c.o.enviarTexto("que horas são?"))
        runCurrent()
        assertEquals(listOf("que horas são?"), c.api.textos)
        assertEquals("que horas são?", c.estado.falaPedro)
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
        c.texto("Dez horas.")
        c.fim("Dez horas.", audio = true)
        assertTrue(c.voz.tocados.isEmpty())
        assertTrue(c.voz.gravacoes.isEmpty())
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals("Dez horas.", c.estado.legenda)
    }

    @Test
    fun turnoDeTextoComVozPedeAudio() = runTest {
        val c = Cena(this, vozEmTexto = true)
        c.api.aceito = TurnoAceito(T1, "nuvem")
        c.o.enviarTexto("oi")
        runCurrent()
        c.texto("Oi.")
        assertTrue("na nuvem o áudio só existe com o fim", c.voz.tocados.isEmpty())
        c.fim("Oi.", audio = true)
        assertEquals(1, c.voz.tocados.size)
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
        c.vozDiz(EventoVoz.AudioComecou)
        assertEquals(EstadoCondessa.FALANDO, c.estado.condessa)
    }

    @Test
    fun audio410FicaSoNaLegenda() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.texto("Oi.")
        assertEquals(1, c.voz.tocados.size)
        c.fim("Oi.", audio = true)
        // O Tocador recebe 410: acaba sem nunca ter começado.
        c.vozDiz(EventoVoz.AudioAcabou)
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals("Oi.", c.estado.legenda)
        assertEquals(0, c.voz.parou)
    }

    @Test
    fun turnoComFalhaNaoPedeAudio() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.fim("Tive um problema.", audio = false, ok = false, erro = "pc_caiu")
        assertTrue(c.voz.tocados.isEmpty())
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals("Tive um problema.", c.estado.legenda)
    }

    @Test
    fun fimDoPcSemAudioAindaTentaOAudio() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.fim("Oi.", audio = false)
        assertEquals(1, c.voz.tocados.size)
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
    }

    @Test
    fun ouvidoDoFimPreencheALinhaDoPedroSoSeFaltar() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.fim("Oi.", audio = false, ouvido = "oi do fim")
        assertEquals("oi do fim", c.estado.falaPedro)

        val d = Cena(this)
        d.turnoDeVoz()
        d.ouvido("oi do sse")
        d.fim("Oi.", audio = false, ouvido = "oi do fim")
        assertEquals("oi do sse", d.estado.falaPedro)
    }

    @Test
    fun dedupePorIdEReconexaoComUltimoId() = runTest {
        val c = Cena(this)
        val outros = ArrayList<EventoSse>()
        backgroundScope.launch { c.o.outros.collect { outros += it } }
        runCurrent()

        c.sse("evento", """{"x":1}""", id = "a")
        c.sse("evento", """{"x":1}""", id = "a")
        c.sse("confirma", """{"pedido":"p"}""", id = "b")
        c.sse("ping", "{}")
        c.sse("estado", "{}")
        assertEquals(listOf("evento", "confirma", "estado"), outros.map { it.nome })

        c.turnoDeVoz()
        c.texto("Primeira.", id = "c")
        c.texto("Repetida.", id = "c")
        assertEquals("Primeira.", c.estado.legenda)

        c.o.aoFundo()
        c.o.aoVisivel()
        runCurrent()
        assertEquals(listOf(null, "c"), c.fonte.pedidos)
    }

    @Test
    fun sseSoComAppVisivel() = runTest {
        val c = Cena(this)
        c.o.aoFundo()
        runCurrent()
        assertEquals(0, c.fonte.fluxo.subscriptionCount.value)
        c.o.aoVisivel()
        c.o.aoVisivel()
        runCurrent()
        assertEquals(1, c.fonte.fluxo.subscriptionCount.value)
    }

    @Test
    fun eventoQueChegaAntesDo202NaoSePerde() = runTest {
        val c = Cena(this)
        c.api.portao = CompletableDeferred()
        c.turnoDeVoz()
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
        assertNull(c.estado.turno)

        c.ouvido("oi")
        c.texto("Oi.")
        c.texto("de outro turno", turno = "OUTRO")
        assertEquals("", c.estado.legenda)

        c.api.portao!!.complete(Unit)
        runCurrent()
        assertEquals(T1, c.estado.turno)
        assertEquals("oi", c.estado.falaPedro)
        assertEquals("Oi.", c.estado.legenda)
        assertEquals(1, c.voz.tocados.size)
    }

    @Test
    fun turnoAlheioEDadosRuinsNaoMexem() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.texto("alheio", turno = "OUTRO")
        c.fim("alheio", audio = true, turno = "OUTRO")
        c.sse("turno.texto", "não é json")
        c.sse("turno.fim", """{"turno":"$T1"}""")
        c.sse("turno.ouvido", """{"texto":"sem turno"}""")
        assertEquals("", c.estado.legenda)
        assertEquals("", c.estado.falaPedro)
        assertEquals(EstadoCondessa.PENSANDO, c.estado.condessa)
        assertTrue(c.voz.tocados.isEmpty())
    }

    @Test
    fun gravacaoCurtaOuCanceladaNaoPosta() = runTest {
        val c = Cena(this)
        c.o.acordar(Gatilho.SEGURAR)
        runCurrent()
        c.o.cancelar()
        assertEquals(1, c.voz.cancelou)
        c.voz.gravacao.complete(null)
        runCurrent()
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertTrue(c.api.audios.isEmpty())
    }

    @Test
    fun microfoneQueFalhaViraFrase() = runTest {
        val c = Cena(this)
        c.o.acordar(Gatilho.SEGURAR)
        runCurrent()
        c.voz.gravacao.completeExceptionally(IllegalStateException("AudioRecord"))
        runCurrent()
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals("Não consegui usar o microfone.", c.estado.legenda)
    }

    @Test
    fun bargeInParaAFalaEGravaDeNovo() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.texto("Falando longo.")
        c.vozDiz(EventoVoz.AudioComecou)
        assertEquals(EstadoCondessa.FALANDO, c.estado.condessa)

        c.voz.gravacao = CompletableDeferred()
        c.vozDiz(EventoVoz.WakeDetectado)
        assertEquals(1, c.voz.parou)
        assertEquals(EstadoCondessa.OUVINDO, c.estado.condessa)
        assertEquals(listOf(Gatilho.SEGURAR, Gatilho.WAKE), c.voz.gravacoes)
        assertEquals("", c.estado.legenda)

        c.vozDiz(EventoVoz.FimDeFala)
        c.voz.gravacao.complete(OGG)
        runCurrent()
        assertEquals(2, c.api.audios.size)
    }

    @Test
    fun wakeEmPensandoEBloqueioNaoGravam() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.vozDiz(EventoVoz.WakeDetectado)
        assertEquals(1, c.voz.gravacoes.size)
        assertFalse(c.o.enviarTexto("agora não"))

        val d = Cena(this)
        d.maquina.tratar(Evento.Bloqueio(true))
        d.o.acordar(Gatilho.SEGURAR)
        runCurrent()
        assertTrue(d.voz.gravacoes.isEmpty())
        assertFalse(d.o.enviarTexto("oi"))
        assertTrue(d.api.textos.isEmpty())
    }

    @Test
    fun erroDoPostViraFraseRefinada() = runTest {
        val c = Cena(this, refinar = { ErroAyanami.SemConexao(Conexao.SEM_TAILSCALE) })
        c.api.falha = ErroAyanami.Http(503, "x", "A Ayanami está indisponível agora.")
        c.turnoDeVoz()
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals("Sem conexão com a Ayanami.", c.estado.legenda)
        assertTrue(c.anel.linhas().isEmpty())
    }

    @Test
    fun cinquentaSegundosParamOPlayer() = runTest {
        val c = Cena(this)
        c.turnoDeVoz()
        c.texto("Oi.")
        c.vozDiz(EventoVoz.AudioComecou)
        advanceTimeBy(49_000)
        runCurrent()
        assertEquals(EstadoCondessa.FALANDO, c.estado.condessa)
        advanceTimeBy(1_250)
        runCurrent()
        assertEquals(EstadoCondessa.DORMINDO, c.estado.condessa)
        assertEquals(MaquinaCondessa.NAO_RESPONDEU, c.estado.legenda)
        assertEquals(1, c.voz.parou)
    }

    @Test
    fun medicoesDoTurnoSemTextoNemToken() = runTest {
        val c = Cena(this)
        c.api.portao = CompletableDeferred()
        c.turnoDeVoz()
        advanceTimeBy(100)
        c.api.portao!!.complete(Unit)
        runCurrent()
        advanceTimeBy(300)
        runCurrent()
        c.ouvido("segredo do pedro")
        c.texto("segredo dela")
        c.texto("segredo dela de novo")
        advanceTimeBy(250)
        runCurrent()
        c.vozDiz(EventoVoz.AudioComecou)
        c.fim("segredo dela", audio = true)

        val m = c.anel.medicoes()
        assertEquals(listOf(Marco.SOLTAR, Marco.ACEITO, Marco.TEXTO, Marco.AUDIO), m.map { it.marco })
        assertEquals(setOf(T1), m.map { it.turno }.toSet())
        assertEquals(listOf(0L, 100L, 400L, 650L), m.map { it.tMs - m[0].tMs })
        assertEquals(Percentis(650, 650, 1), c.anel.percentis(Marco.AUDIO))

        val log = c.anel.linhas().joinToString("\n")
        assertTrue(log.contains("t_soltar") && log.contains("t_202") && log.contains("t_turno_texto") && log.contains("t_1o_audio"))
        assertFalse(log.contains("segredo"))
        assertFalse(log.contains(TOKEN))
    }

    @Test
    fun anelGuardaAsUltimas200EPercentis() {
        val a = AnelMedicoes()
        for (i in 1..150) {
            a.registrar("t$i", Marco.SOLTAR, 0)
            a.registrar("t$i", Marco.ACEITO, i.toLong())
        }
        assertEquals(200, a.linhas().size)
        // Sobram os turnos 51..150 (100 inteiros): o mais antigo no anel é o t_soltar do t51.
        assertEquals("t51 t_soltar 0", a.linhas().first())
        assertEquals(Percentis(100, 140, 100), a.percentis(Marco.ACEITO))
        assertNull(a.percentis(Marco.AUDIO))
    }
}
