package br.com.dekasis.condessa.rede

import app.cash.turbine.test
import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.Cofre
import br.com.dekasis.condessa.rede.android.CofreArquivo
import br.com.dekasis.condessa.rede.android.PoliticaHost
import br.com.dekasis.condessa.rede.logica.AcaoPedido
import br.com.dekasis.condessa.rede.logica.AvisoSessao
import br.com.dekasis.condessa.rede.logica.CasaEstado
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.JsonAyanami
import br.com.dekasis.condessa.rede.logica.Preferencias
import br.com.dekasis.condessa.rede.logica.RetratoVersao
import br.com.dekasis.condessa.rede.logica.TarefaOut
import br.com.dekasis.condessa.rede.logica.TurnoFim
import br.com.dekasis.condessa.rede.logica.VersaoApp
import br.com.dekasis.condessa.rede.teste.AyanamiFalsa
import java.io.File
import java.nio.file.Files
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

private val CHAVE: SecretKey = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
private val LOCAL = PoliticaHost(exigirHttps = false, sufixo = null)

class ApiAyanamiTest {
    private lateinit var dir: File
    private lateinit var falsa: AyanamiFalsa
    private lateinit var cofre: Cofre
    private lateinit var api: ApiAyanami

    @Before fun antes() {
        dir = Files.createTempDirectory("rede").toFile()
        falsa = AyanamiFalsa().iniciar()
        cofre = CofreArquivo(File(dir, "cofre.bin")) { CHAVE }
        api = ApiAyanami(cofre, politica = LOCAL)
    }

    @After fun depois() {
        falsa.close()
        dir.deleteRecursively()
    }

    private suspend fun parear() = api.trocarCodigo(falsa.base, AyanamiFalsa.CODIGO, "celular-pedro")

    private inline fun erro(bloco: () -> Unit): ErroAyanami {
        try {
            bloco()
        } catch (e: ErroAyanami) {
            return e
        }
        fail("esperava ErroAyanami")
        throw AssertionError()
    }

    // --- CA-M39 ------------------------------------------------------------------------------

    @Test fun `CA-M39 todas as rotas do ClienteAyanami respondem 2xx com campo extra`() = runTest {
        falsa.campoExtra = true
        val p = parear()
        assertEquals(AyanamiFalsa.TOKEN, p.token)
        assertEquals(AyanamiFalsa.TOKEN, cofre.ler(Cofre.TOKEN))

        assertTrue(api.saude().ok)
        assertEquals("pc", api.turnoTexto("oi").modo)
        assertEquals("01JTURNO0000000000000000AA", api.turnoAudio(AyanamiFalsa.OGG).turno)
        api.confirmar("01JPEDIDO", true)
        assertEquals("sala", api.casaEstado().tvs.single().id)
        assertTrue(api.casaAcao("TV da sala", AcaoPedido(intent = "tv.volume", slots = listOf(listOf("nivel", "10")))).ok)
        assertEquals("noticia", api.feed(null).single().tipo)
        assertEquals(40, api.tarefas().single().progresso)
        api.cancelarTarefa("00000000-0000-0000-0000-000000000001")
        assertTrue("workers" in api.servidor())
        api.preferencias(Preferencias(silencio = "23:00-07:30"))
        api.assinarPush("https://ntfy.exemplo.ts.net/up123", "chave-falsa", "auth-falso")
        assertEquals(7, api.appVersao()!!.versionCode)
        assertEquals(listOf(512, 768), api.retratoVersao()!!.lados)
        val apk = File(dir, "a.apk")
        assertEquals(AyanamiFalsa.APK.size.toLong(), api.baixarApk(apk, 0))
        val pac = File(dir, "p.zip")
        assertEquals(AyanamiFalsa.PACOTE.size.toLong(), api.baixarRetrato(512, pac, 0))
        assertEquals(AyanamiFalsa.MODELOS.size.toLong(), api.baixarModelos(File(dir, "m.zip")))
        api.sair()
        assertNull(cofre.ler(Cofre.TOKEN))

        val esperadas = setOf(
            "POST /v1/pareamento/trocar", "GET /saude", "POST /v1/turno", "POST /v1/confirma/01JPEDIDO",
            "GET /v1/casa/estado", "POST /v1/casa/acao", "GET /v1/feed", "GET /v1/tarefas",
            "DELETE /v1/tarefas/00000000-0000-0000-0000-000000000001", "GET /v1/servidor",
            "PUT /v1/dispositivo/preferencias", "POST /v1/push/assinar", "GET /v1/app/versao", "GET /v1/app/apk",
            "GET /v1/retrato/versao", "GET /v1/retrato/pacote", "GET /v1/retrato/modelos", "DELETE /v1/dispositivo",
        )
        assertEquals(esperadas, falsa.rotasChamadas())
        val audio = falsa.pedidos.first { it.url.encodedPath == "/v1/turno" && it.headers["Content-Type"]!!.startsWith("multipart") }
        assertTrue(audio.body!!.utf8().contains("audio/ogg;codecs=opus"))
        assertTrue(falsa.pedidos.filter { it.url.encodedPath != "/saude" && "trocar" !in it.url.encodedPath }
            .all { it.headers["Authorization"] == "Bearer ${AyanamiFalsa.TOKEN}" })
    }

    @Test fun `CA-M39 urlAudio e cabecalhos para o ExoPlayer`() = runTest {
        parear()
        assertEquals(falsa.base + "v1/turno/01JT/audio", api.urlAudio("01JT"))
        assertEquals(mapOf("Authorization" to "Bearer ${AyanamiFalsa.TOKEN}"), api.cabecalhos())
    }

    @Test fun `CA-M39 404 vira null em appVersao e retratoVersao`() = runTest {
        parear()
        falsa.semVersaoApp = true
        falsa.semRetrato = true
        assertNull(api.appVersao())
        assertNull(api.retratoVersao())
    }

    @Test fun `CA-M39 casaAcao 202 vira pedido de confirmacao`() = runTest {
        parear()
        falsa.falhar("POST /v1/casa/acao", 202)
        // Corpo da falha é "{}": sem `confirma`, mas ok=false e precisa confirmar.
        val res = api.casaAcao(null, AcaoPedido(intent = "tv.power_off"))
        assertFalse(res.ok)
        assertTrue(res.precisaConfirmar)
    }

    @Test fun `CA-M39 desserializacao estrita, campo extra ignorado`() {
        fun <T> confere(s: KSerializer<T>, json: String, obrigatorio: String) {
            val extra = "{\"_novo\":{\"a\":1}," + json.trim().drop(1)
            assertNotNull(JsonAyanami.decodeFromString(s, extra))
            val obj = JsonAyanami.parseToJsonElement(json).jsonObject
            val sem = JsonObject(obj - obrigatorio).toString()
            try {
                JsonAyanami.decodeFromString(s, sem)
                fail("$obrigatorio faltando deveria falhar")
            } catch (_: SerializationException) {
            }
        }
        confere(TurnoFim.serializer(), """{"turno":"t","ok":true,"texto":"a","audio":false,"ouvido":"x"}""", "ok")
        confere(
            CasaEstado.serializer(),
            """{"online":true,"visto":null,"tvs":[],"estados":[],"apps":[]}""",
            "estados",
        )
        confere(
            TarefaOut.serializer(),
            """{"id":"1","tipo":"a","titulo":"b","estado":"ok","progresso":null,"frase":null,"origem":"c",
               "criada":"d","atualizada":"e","resultado":{"texto":"r","dados":null},"erro":null}""",
            "estado",
        )
        confere(
            VersaoApp.serializer(),
            """{"versionCode":1,"versionName":"1","sha256":"a","bytes":1,"minimo":1,"notas":"","publicado":"p","cert_sha256":"c"}""",
            "cert_sha256",
        )
        confere(
            RetratoVersao.serializer(),
            """{"versao":"v","lados":[512],"pacotes":{"512":{"sha256":"s","bytes":2}},"modelos":null,"gerando":true}""",
            "gerando",
        )
    }

    @Test fun `Range retoma download cortado no meio`() = runTest {
        parear()
        val apk = File(dir, "c.apk")
        falsa.cortar("GET /v1/app/apk", 4_000)
        val e = erro { api.baixarApk(apk, 0) }
        assertTrue(e is ErroAyanami.SemConexao)
        assertEquals(4_000L, apk.length())
        assertEquals(AyanamiFalsa.APK.size.toLong(), api.baixarApk(apk, apk.length()))
        assertArrayEquals(AyanamiFalsa.APK, apk.readBytes())
        assertEquals("bytes=4000-", falsa.pedidos.last().headers["Range"])
    }

    // --- CA-M4 -------------------------------------------------------------------------------

    @Test fun `CA-M4 4xx e 5xx viram frase pt-BR sem stack trace`() = runTest {
        parear()
        val casos = listOf(403 to "", 404 to "", 409 to "", 410 to "", 413 to "", 415 to "", 429 to "",
            503 to "casa_offline", 504 to "tempo_esgotado", 500 to "", 422 to "")
        val frases = mutableSetOf<String>()
        for ((status, codigo) in casos) {
            falsa.falhar("GET /v1/casa/estado", status, codigo)
            val e = erro { api.casaEstado() }
            assertTrue("$status", e is ErroAyanami.Http)
            e as ErroAyanami.Http
            assertEquals(status, e.status)
            assertEquals(codigo, e.codigo)
            assertTrue(e.frase.isNotBlank())
            assertFalse(e.frase, Regex("Exception|\\bat |\\{|null|HTTP", RegexOption.IGNORE_CASE).containsMatchIn(e.frase))
            assertEquals(0, e.stackTrace.size)
            assertEquals(e.frase, e.toString())
            frases += e.frase
        }
        assertEquals("A casa está desligada da Ayanami.", ErroAyanami.frase(503, "casa_offline"))
        assertTrue("frases distintas por status", frases.size >= 10)
        assertNotNull(cofre.ler(Cofre.TOKEN))
    }

    @Test fun `CA-M4 401 apaga o cofre e emite IrParaParear`() = runTest {
        parear()
        api.avisos.test {
            falsa.falhar("GET /v1/feed", 401)
            val e = erro { api.feed(null) }
            assertTrue(e is ErroAyanami.NaoAutorizado)
            assertEquals("O aparelho saiu da Ayanami; pareie de novo.", e.frase)
            assertEquals(AvisoSessao.IrParaParear, awaitItem())
        }
        assertNull(cofre.ler(Cofre.TOKEN))
        assertNull(cofre.ler(Cofre.BASE))
    }

    @Test fun `CA-M4 Ayanami fora vira SemConexao`() = runTest {
        parear()
        falsa.close()
        val e = erro { api.saude() }
        assertTrue(e is ErroAyanami.SemConexao)
        assertEquals("Sem conexão com a Ayanami.", e.frase)
    }

    @Test fun `codigo errado no pareamento nao grava nada`() = runTest {
        val e = erro { api.trocarCodigo(falsa.base, "000000", "celular-pedro") }
        assertEquals(400, (e as ErroAyanami.Http).status)
        assertEquals("codigo_invalido", e.codigo)
        assertNull(cofre.ler(Cofre.TOKEN))
        assertNull(cofre.ler(Cofre.BASE))
    }

    // --- CA-M25 (parte da ApiAyanami) --------------------------------------------------------

    @Test fun `CA-M25 politica real recusa http e host fora do ts net`() = runTest {
        val real = ApiAyanami(cofre)
        for (base in listOf("http://ayanami.exemplo.ts.net", "https://ayanami.exemplo.com", falsa.base)) {
            val e = erro { real.trocarCodigo(base, AyanamiFalsa.CODIGO, "celular-pedro") }
            assertEquals(base, "host_recusado", (e as ErroAyanami.Http).codigo)
        }
        assertEquals(0, falsa.servidor.requestCount)
        assertNull(cofre.ler(Cofre.TOKEN))
    }

    @Test fun `CA-M25 redirecionamento para outro host e recusado`() = runTest {
        parear()
        val outro = MockWebServer()
        outro.start()
        try {
            val alvo = outro.url("/v1/casa/estado")
            falsa.servidor.dispatcher = object : Dispatcher() {
                override fun dispatch(request: RecordedRequest): MockResponse =
                    MockResponse.Builder().code(302).addHeader("Location", alvo.toString()).build()
            }
            val e = erro { api.casaEstado() }
            assertEquals("host_recusado", (e as ErroAyanami.Http).codigo)
            assertEquals(0, outro.requestCount)
        } finally {
            outro.close()
        }
    }
}

class CofreTest {
    private val dir = Files.createTempDirectory("cofre").toFile()
    private val arq = File(dir, "cofre.bin")

    @After fun depois() {
        dir.deleteRecursively()
    }

    @Test fun `CA-M25 grava, le e apaga sem token em claro`() {
        val c = CofreArquivo(arq) { CHAVE }
        c.gravar(Cofre.TOKEN, AyanamiFalsa.TOKEN)
        c.gravar(Cofre.BASE, "https://ayanami.exemplo.ts.net/")
        c.gravar(Cofre.TOKEN, AyanamiFalsa.TOKEN) // regrava com IV novo
        assertEquals(AyanamiFalsa.TOKEN, c.ler(Cofre.TOKEN))
        assertEquals("https://ayanami.exemplo.ts.net/", CofreArquivo(arq) { CHAVE }.ler(Cofre.BASE))
        val bruto = arq.readBytes().toString(Charsets.ISO_8859_1)
        assertFalse(bruto.contains(AyanamiFalsa.TOKEN))
        assertFalse(bruto.contains("ayn_"))
        assertFalse(bruto.contains("exemplo"))
        assertNull(c.ler("nada"))
        c.apagar()
        assertFalse(arq.exists())
        assertNull(c.ler(Cofre.TOKEN))
    }

    @Test fun `CA-M25 chave errada ou arquivo adulterado nao abre`() {
        CofreArquivo(arq) { CHAVE }.gravar(Cofre.TOKEN, AyanamiFalsa.TOKEN)
        val outra = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
        assertNull(CofreArquivo(arq) { outra }.ler(Cofre.TOKEN))
        arq.writeText("lixo")
        assertNull(CofreArquivo(arq) { CHAVE }.ler(Cofre.TOKEN))
    }
}
