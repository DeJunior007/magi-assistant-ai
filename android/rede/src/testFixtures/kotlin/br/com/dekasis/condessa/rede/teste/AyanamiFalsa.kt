package br.com.dekasis.condessa.rede.teste

import br.com.dekasis.condessa.rede.logica.Relogio
import java.io.Closeable
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.HttpUrl
import okio.Buffer

/** Relógio de teste: anda só quando mandam. */
class RelogioFalso(var agora: Long = 0L) : Relogio {
    override fun agoraMs(): Long = agora
    fun andar(ms: Long) { agora += ms }
}

/**
 * Ayanami falsa (spec §13): `MockWebServer` com as rotas da spec §9 e da Ayanami §2.2 usadas pelo
 * app. Conta chamadas por `"MÉTODO /caminho"`, injeta falhas (status + `{"erro":código}`), atraso e
 * corte no meio de download. Token e host são falsos e fixos (repo público).
 */
class AyanamiFalsa : Closeable {
    companion object {
        const val TOKEN = "ayn_celular_FALSOfalsoFALSOfalsoFALSOfalsoFALSOfalsoFAL"
        const val CODIGO = "482913"
        val APK: ByteArray = ByteArray(10_000) { (it % 251).toByte() }
        val PACOTE: ByteArray = ByteArray(6_000) { (it % 241).toByte() }
        val MODELOS: ByteArray = ByteArray(3_000) { (it % 239).toByte() }
        val OGG: ByteArray = "OggS".toByteArray() + ByteArray(60)
    }

    val servidor = MockWebServer()
    private val chamadas = ConcurrentHashMap<String, AtomicInteger>()
    private val falhas = ConcurrentHashMap<String, MockResponse>()
    private val atrasos = ConcurrentHashMap<String, Long>()
    private val cortes = ConcurrentHashMap<String, Int>()

    /** Pedidos recebidos (para conferir cabeçalhos/corpos). */
    val pedidos: MutableList<RecordedRequest> = CopyOnWriteArrayList()

    /** Linhas cruas do `/v1/eventos` (SSE roteirizado; A1.2 usa). */
    val roteiroSse: MutableList<String> = CopyOnWriteArrayList()

    /** Campo extra em todo corpo JSON de objeto (testa `ignoreUnknownKeys`). */
    var campoExtra: Boolean = false

    var semVersaoApp = false
    var semRetrato = false

    fun iniciar(): AyanamiFalsa = apply {
        servidor.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse = responder(request)
        }
        servidor.start()
    }

    /** `http://localhost:<porta>/` — base pareada nos testes. */
    val base: String get() = servidor.url("/").toString()

    fun chamadas(rota: String): Int = chamadas[rota]?.get() ?: 0
    fun rotasChamadas(): Set<String> = chamadas.filterValues { it.get() > 0 }.keys

    fun falhar(rota: String, status: Int, codigo: String = "") {
        val corpo = if (codigo.isEmpty()) "{}" else """{"erro":"$codigo"}"""
        falhas[rota] = MockResponse.Builder().code(status).addHeader("Content-Type", "application/json").body(corpo).build()
    }

    fun limparFalhas() = falhas.clear()
    fun atrasar(rota: String, ms: Long) { atrasos[rota] = ms }

    /** O próximo download em [rota] manda só [bytes] bytes e corta a conexão. */
    fun cortar(rota: String, bytes: Int) { cortes[rota] = bytes }

    override fun close() = servidor.close()

    private fun responder(r: RecordedRequest): MockResponse {
        val url: HttpUrl = r.url
        val rota = "${r.method} ${url.encodedPath}"
        pedidos += r
        chamadas.getOrPut(rota) { AtomicInteger() }.incrementAndGet()
        val resp = falhas[rota] ?: rotear(r, url, rota)
        val atraso = atrasos[rota] ?: return resp
        return resp.newBuilder().headersDelay(atraso, TimeUnit.MILLISECONDS).build()
    }

    private fun rotear(r: RecordedRequest, url: HttpUrl, rota: String): MockResponse {
        val publica = rota == "GET /saude" || rota == "POST /v1/pareamento/trocar"
        if (!publica && r.headers["Authorization"] != "Bearer $TOKEN") return json(401, """{"erro":"token"}""")
        val p = url.encodedPath
        return when {
            rota == "GET /saude" -> json(200, SAUDE)
            rota == "POST /v1/pareamento/trocar" ->
                if (r.body?.utf8()?.contains(CODIGO) == true) {
                    json(201, """{"token":"$TOKEN","nome":"celular-pedro","escopos":["conversa","casa","feed","tarefas"]}""")
                } else {
                    json(400, """{"erro":"codigo_invalido"}""")
                }
            rota == "POST /v1/turno" -> json(202, """{"turno":"01JTURNO0000000000000000AA","modo":"pc"}""")
            rota == "GET /v1/eventos" -> MockResponse.Builder().code(200)
                .addHeader("Content-Type", "text/event-stream").body(roteiroSse.joinToString("")).build()
            r.method == "GET" && p.startsWith("/v1/turno/") && p.endsWith("/audio") -> binario(r, rota, OGG, "audio/ogg;codecs=opus")
            r.method == "GET" && p.startsWith("/v1/turno/") ->
                json(200, """{"turno":"${p.split('/')[3]}","estado":"fim","fim":$TURNO_FIM}""")
            r.method == "POST" && p.startsWith("/v1/confirma/") -> json(200, "{}")
            rota == "GET /v1/casa/estado" -> json(200, CASA)
            rota == "POST /v1/casa/acao" -> json(200, """{"ok":true,"fala":"Pronto.","dados":{"tv":"sala"}}""")
            rota == "GET /v1/feed" -> json(200, """{"cards":[{"tipo":"noticia","titulo":"T","resumo":"R","ts":"2026-10-29T10:00:00Z","ref":"n1"}]}""")
            rota == "GET /v1/tarefas" -> json(200, """{"tarefas":[$TAREFA]}""")
            r.method == "DELETE" && p.startsWith("/v1/tarefas/") -> json(202, """{"estado":"cancelando"}""")
            rota == "GET /v1/servidor" -> json(200, """{"workers":{"rapido":"2026-10-29T10:00:00Z"},"fila":{}}""")
            rota == "PUT /v1/dispositivo/preferencias" -> vazio(204)
            rota == "DELETE /v1/dispositivo" -> vazio(204)
            rota == "POST /v1/push/assinar" -> vazio(201)
            rota == "GET /v1/app/versao" -> if (semVersaoApp) json(404, """{"erro":"sem_versao"}""") else json(200, versaoApp())
            rota == "GET /v1/app/apk" -> binario(r, rota, APK, "application/vnd.android.package-archive")
            rota == "GET /v1/retrato/versao" -> if (semRetrato) json(404, """{"erro":"sem_retrato"}""") else json(200, RETRATO)
            rota == "GET /v1/retrato/pacote" ->
                if (url.queryParameter("lado") in setOf("512", "768")) binario(r, rota, PACOTE, "application/zip") else json(422, """{"erro":"lado_invalido"}""")
            rota == "GET /v1/retrato/modelos" -> binario(r, rota, MODELOS, "application/zip")
            else -> json(404, """{"erro":"nao_existe"}""")
        }
    }

    private fun json(status: Int, corpo: String): MockResponse {
        val c = if (campoExtra && corpo.startsWith("{") && corpo != "{}") "{\"_extra_futuro\":[1,{\"x\":null}]," + corpo.drop(1) else corpo
        return MockResponse.Builder().code(status).addHeader("Content-Type", "application/json").body(c).build()
    }

    private fun vazio(status: Int) = MockResponse.Builder().code(status).build()

    /** `Range: bytes=a-` → 206; corte injetado → manda parte e declara o total. */
    private fun binario(r: RecordedRequest, rota: String, dados: ByteArray, tipo: String): MockResponse {
        val inicio = r.headers["Range"]?.removePrefix("bytes=")?.substringBefore('-')?.toIntOrNull()
        if (inicio != null && inicio >= dados.size) return json(416, """{"erro":"faixa"}""")
        val desde = inicio ?: 0
        val parte = dados.copyOfRange(desde, dados.size)
        val b = MockResponse.Builder().code(if (inicio != null) 206 else 200)
            .addHeader("Content-Type", tipo).addHeader("Accept-Ranges", "bytes").addHeader("ETag", "\"falso\"")
        if (inicio != null) b.addHeader("Content-Range", "bytes $desde-${dados.size - 1}/${dados.size}")
        val corte = cortes.remove(rota)
        return if (corte != null && corte < parte.size) {
            b.body(Buffer().write(parte, 0, corte)).setHeader("Content-Length", parte.size).build()
        } else {
            b.body(Buffer().write(parte)).build()
        }
    }

    private fun versaoApp() = """{"versionCode":7,"versionName":"0.7.0","sha256":"${"a".repeat(64)}","bytes":${APK.size},""" +
        """"minimo":1,"notas":"Notas.","publicado":"2026-10-29T10:00:00Z","cert_sha256":"${"b".repeat(64)}"}"""
}

private const val SAUDE = """{"ok":true,"banco":"ok","fila":{"rapida":{"todo":0,"doing":1,"failed_24h":0}},""" +
    """"workers":{"rapido":"2026-10-29T10:00:00Z"},"ultimo_backup":{"pc":null,"ayanami":null,"restic":null},""" +
    """"online":{"pc":true,"casa":false,"celulares":1},"app":{"versao":7},"retrato":{"versao":null}}"""

private const val TURNO_FIM = """{"turno":"01JTURNO0000000000000000AA","ok":true,"texto":"Oi.","fala":"Oi.",""" +
    """"cards":[],"expressao":null,"audio":true,"erro":null,"ouvido":"oi condessa"}"""

private const val CASA = """{"online":true,"visto":"2026-10-29T10:00:00Z",""" +
    """"tvs":[{"id":"sala","nome":"TV da sala","driver":"samsung","caps":["power"],"padrao":true}],""" +
    """"estados":[{"id":"sala","nome":"TV da sala","driver":"samsung","online":true,"ligada":true,"volume":null}],""" +
    """"apps":[{"id":"netflix","nome":"Netflix"}]}"""

private const val TAREFA = """{"id":"00000000-0000-0000-0000-000000000001","tipo":"agente","titulo":"Resumo",""" +
    """"estado":"rodando","progresso":40,"frase":null,"origem":"celular","criada":"2026-10-29T10:00:00Z",""" +
    """"atualizada":"2026-10-29T10:01:00Z","resultado":null,"erro":null}"""

private const val RETRATO = """{"versao":"c0123456789ab","lados":[512,768],""" +
    """"pacotes":{"512":{"sha256":"d1","bytes":6000},"768":{"sha256":"d2","bytes":6000}},""" +
    """"modelos":{"sha256":"d3","bytes":3000},"gerando":false}"""
