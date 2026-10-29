package br.com.dekasis.condessa.rede

import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.CofreArquivo
import br.com.dekasis.condessa.rede.android.PoliticaHost
import br.com.dekasis.condessa.rede.android.SseCliente
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.EventoSse
import br.com.dekasis.condessa.rede.teste.AyanamiFalsa
import br.com.dekasis.condessa.rede.teste.RelogioFalso
import java.io.File
import java.nio.file.Files
import java.util.concurrent.TimeUnit
import javax.crypto.KeyGenerator
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.OkHttpClient
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

/** CA-M17 (parte `FonteEventos`): reconexão com `Last-Event-ID` e espera 1→30 s com relógio falso. */
class SseClienteTest {
    private class Parar : RuntimeException()

    private lateinit var falsa: AyanamiFalsa
    private val relogio = RelogioFalso()
    private val esperas = mutableListOf<Long>()

    @Before fun antes() {
        falsa = AyanamiFalsa().iniciar()
    }

    @After fun depois() = falsa.close()

    private fun cliente(vigiaMs: Long = SseCliente.VIGIA_MS, aoDormir: (Int) -> Unit = {}) = SseCliente(
        http = OkHttpClient(),
        url = { falsa.servidor.url("/v1/eventos") },
        cabecalhos = { mapOf("Authorization" to "Bearer ${AyanamiFalsa.TOKEN}") },
        dormir = { ms ->
            relogio.andar(ms)
            esperas += ms
            aoDormir(esperas.size)
        },
        vigiaMs = vigiaMs,
    )

    private fun pedidosSse() = falsa.pedidos.filter { it.url.encodedPath == "/v1/eventos" }

    private val texto = EventoSse("turno.texto", "7", """{"turno":"T","texto":"oi"}""")

    @Test fun `CA-M17 reconecta com Last-Event-ID e ping nao sai`() = runBlocking {
        falsa.roteiroSse += "id: 7\nevent: turno.texto\ndata: {\"turno\":\"T\",\"texto\":\"oi\"}\n\n"
        falsa.roteiroSse += "event: ping\ndata: \n\n: comentario\n\n"
        val evs = withTimeout(10_000) { cliente().eventos(null).take(2).toList() }
        assertEquals(listOf(texto, texto), evs)
        assertEquals(listOf(1_000L), esperas)
        val p = pedidosSse()
        assertNull(p[0].headers["Last-Event-ID"])
        assertEquals("text/event-stream", p[0].headers["Accept"])
        assertEquals("Bearer ${AyanamiFalsa.TOKEN}", p[0].headers["Authorization"])
        assertEquals("7", p[1].headers["Last-Event-ID"])
    }

    @Test fun `CA-M17 ultimoId inicial vai no primeiro pedido`() = runBlocking {
        falsa.roteiroSse += "data: x\n\n"
        withTimeout(10_000) { cliente().eventos("3").take(1).toList() }
        assertEquals("3", pedidosSse()[0].headers["Last-Event-ID"])
    }

    @Test fun `CA-M17 espera 1 2 4 8 16 30 30 s com relogio falso`() = runBlocking {
        falsa.falhar("GET /v1/eventos", 503)
        val c = cliente { n -> if (n == 7) throw Parar() }
        try {
            withTimeout(10_000) { c.eventos(null).toList() }
            fail("esperava Parar")
        } catch (e: Parar) {
            // fim do roteiro
        }
        assertEquals(listOf(1_000L, 2_000L, 4_000L, 8_000L, 16_000L, 30_000L, 30_000L), esperas)
        assertEquals(91_000L, relogio.agora)
        assertEquals(7, pedidosSse().size)
    }

    @Test fun `conexao que entregou algo zera a escada`() = runBlocking {
        falsa.falhar("GET /v1/eventos", 503)
        falsa.roteiroSse += "id: 1\ndata: a\n\n"
        val recebidos = mutableListOf<EventoSse>()
        val c = cliente { n ->
            when (n) {
                3 -> falsa.limparFalhas()
                4 -> falsa.falhar("GET /v1/eventos", 503)
                5 -> throw Parar()
            }
        }
        try {
            withTimeout(10_000) { c.eventos(null).collect { recebidos += it } }
        } catch (e: Parar) {
            // fim do roteiro
        }
        assertEquals(listOf(1_000L, 2_000L, 4_000L, 1_000L, 2_000L), esperas)
        assertEquals(listOf(EventoSse("message", "1", "a")), recebidos)
        assertEquals("1", pedidosSse()[4].headers["Last-Event-ID"])
    }

    @Test fun `401 encerra com NaoAutorizado`() = runBlocking {
        falsa.falhar("GET /v1/eventos", 401)
        try {
            withTimeout(10_000) { cliente().eventos(null).toList() }
            fail("esperava NaoAutorizado")
        } catch (e: ErroAyanami.NaoAutorizado) {
            assertTrue(esperas.isEmpty())
        }
    }

    @Test fun `vigia sem bytes derruba e reconecta`() = runBlocking {
        MockWebServer().use { s ->
            s.start()
            repeat(2) {
                s.enqueue(
                    MockResponse.Builder().code(200).addHeader("Content-Type", "text/event-stream")
                        .body("data: a\n\ndata: b\n\n").throttleBody(9, 1, TimeUnit.SECONDS).build(),
                )
            }
            val c = SseCliente(OkHttpClient(), { s.url("/v1/eventos") }, { emptyMap() }, { esperas += it }, vigiaMs = 40)
            val evs = withTimeout(10_000) { c.eventos(null).take(2).toList() }
            assertEquals(listOf("a", "a"), evs.map { it.dados })
            assertEquals(listOf(1_000L), esperas)
        }
    }

    @Test fun `daApi usa a base pareada e o token do cofre`() = runBlocking {
        val dir: File = Files.createTempDirectory("sse").toFile()
        try {
            val chave = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
            val cofre = CofreArquivo(File(dir, "cofre.bin")) { chave }
            val api = ApiAyanami(cofre, politica = PoliticaHost(exigirHttps = false, sufixo = null))
            api.trocarCodigo(falsa.base, AyanamiFalsa.CODIGO, "celular-pedro")
            falsa.roteiroSse += "event: estado\ndata: {}\n\n"
            val evs = withTimeout(10_000) { SseCliente.daApi(api, cofre).eventos(null).take(1).toList() }
            assertEquals(listOf(EventoSse("estado", null, "{}")), evs)
        } finally {
            dir.deleteRecursively()
        }
    }
}
