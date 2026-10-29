package br.com.dekasis.condessa.rede.android

import br.com.dekasis.condessa.rede.logica.AcaoPedido
import br.com.dekasis.condessa.rede.logica.AcaoResultado
import br.com.dekasis.condessa.rede.logica.AvisoSessao
import br.com.dekasis.condessa.rede.logica.Card
import br.com.dekasis.condessa.rede.logica.CasaEstado
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.JsonAyanami
import br.com.dekasis.condessa.rede.logica.Pareado
import br.com.dekasis.condessa.rede.logica.Preferencias
import br.com.dekasis.condessa.rede.logica.RetratoVersao
import br.com.dekasis.condessa.rede.logica.Saude
import br.com.dekasis.condessa.rede.logica.TarefaOut
import br.com.dekasis.condessa.rede.logica.TurnoAceito
import br.com.dekasis.condessa.rede.logica.VersaoApp
import java.io.File
import java.io.IOException
import java.io.RandomAccessFile
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonObject
import okhttp3.Call
import okhttp3.Callback
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response

/**
 * Quem pode receber pedidos (spec §8.1): só `https://`, só host `*.ts.net`, só o host:porta pareado.
 * Nos testes (`MockWebServer` em `http://localhost`) usa-se `PoliticaHost(exigirHttps = false,
 * sufixo = null)`, que ainda exige o host:porta pareado.
 */
data class PoliticaHost(val exigirHttps: Boolean = true, val sufixo: String? = ".ts.net") {
    fun aceita(url: HttpUrl, pareado: HttpUrl?): Boolean =
        (!exigirHttps || url.isHttps) &&
            (sufixo == null || url.host.endsWith(sufixo)) &&
            pareado != null && url.host == pareado.host && url.port == pareado.port
}

/** O interceptor recusou o destino (nunca chega a abrir conexão). */
class HostRecusado : IOException("host_recusado")

/** `ClienteAyanami` em OkHttp + kotlinx.serialization (spec §2, §8.1). dono: A1.1. */
class ApiAyanami(
    private val cofre: Cofre,
    cliente: OkHttpClient = OkHttpClient(),
    private val politica: PoliticaHost = PoliticaHost(),
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : ClienteAyanami {

    private val avisosMut = MutableSharedFlow<AvisoSessao>(extraBufferCapacity = 4)

    /** `IrParaParear` depois de um 401 (o token já foi apagado). */
    val avisos: SharedFlow<AvisoSessao> = avisosMut.asSharedFlow()

    @Volatile private var basePendente: HttpUrl? = null

    private val guarda = Interceptor { cadeia ->
        if (!politica.aceita(cadeia.request().url, basePareada())) throw HostRecusado()
        cadeia.proceed(cadeia.request())
    }

    /** O cliente com a guarda de host; o ExoPlayer usa este mesmo (OkHttpDataSource). */
    val http: OkHttpClient = cliente.newBuilder()
        .addInterceptor(guarda)
        .addNetworkInterceptor(guarda) // redirecionamentos também passam pela guarda
        .build()

    private val http4s: OkHttpClient = http.newBuilder().callTimeout(4, TimeUnit.SECONDS).build()

    /** `Authorization` para quem baixa por fora (ExoPlayer). Vazio se não pareado. */
    fun cabecalhos(): Map<String, String> =
        cofre.ler(Cofre.TOKEN)?.let { mapOf("Authorization" to "Bearer $it") } ?: emptyMap()

    // --- ClienteAyanami -------------------------------------------------------------------

    override suspend fun saude(): Saude = executar(pedido("/saude"), http4s, aceita = setOf(503)) { r ->
        JsonAyanami.decodeFromString(Saude.serializer(), r.texto())
    }

    override suspend fun trocarCodigo(base: String, codigo: String, nome: String): Pareado {
        val url = base.trim().toHttpUrlOrNull()?.newBuilder()?.encodedPath("/")?.query(null)?.fragment(null)?.build()
        if (url == null || !politica.aceita(url, url)) throw recusado()
        basePendente = url
        try {
            val corpo = buildJsonObject { put("codigo", codigo); put("nome", nome) }
            val p = executar(pedido("/v1/pareamento/trocar", autenticar = false).post(json(corpo))) { r ->
                JsonAyanami.decodeFromString(Pareado.serializer(), r.texto())
            }
            cofre.gravar(Cofre.BASE, url.toString())
            cofre.gravar(Cofre.TOKEN, p.token)
            return p
        } finally {
            basePendente = null
        }
    }

    override suspend fun turnoTexto(texto: String): TurnoAceito =
        aceitarTurno(json(buildJsonObject { put("texto", texto) }))

    override suspend fun turnoAudio(ogg: ByteArray): TurnoAceito = aceitarTurno(
        MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("audio", "turno.ogg", ogg.toRequestBody(OGG))
            .build(),
    )

    override fun urlAudio(turno: String): String = url("/v1/turno/${seg(turno)}/audio").toString()

    override suspend fun confirmar(pedido: String, resposta: Boolean) =
        semCorpo(pedido("/v1/confirma/${seg(pedido)}").post(json(buildJsonObject { put("resposta", resposta) })))

    override suspend fun casaEstado(): CasaEstado = executar(pedido("/v1/casa/estado")) { r ->
        JsonAyanami.decodeFromString(CasaEstado.serializer(), r.texto())
    }

    override suspend fun casaAcao(tv: String?, pedido: AcaoPedido): AcaoResultado {
        val corpo = buildJsonObject {
            put("tv", tv)
            put("pedido", JsonAyanami.encodeToJsonElement(AcaoPedido.serializer(), pedido))
        }
        return executar(pedido("/v1/casa/acao").post(json(corpo))) { r ->
            val texto = r.texto()
            if (r.code == 202) {
                val id = JsonAyanami.parseToJsonElement(texto).jsonObject["confirma"]?.jsonPrimitive?.contentOrNull
                AcaoResultado(ok = false, precisaConfirmar = true, confirma = id)
            } else {
                JsonAyanami.decodeFromString(AcaoResultado.serializer(), texto)
            }
        }
    }

    override suspend fun feed(antes: String?, n: Int): List<Card> {
        val u = url("/v1/feed").newBuilder().apply { antes?.let { addQueryParameter("antes", it) } }
            .addQueryParameter("n", n.coerceIn(1, 100).toString()).build()
        return executar(pedido(u)) { r -> lista(r.texto(), "cards", Card.serializer()) }
    }

    override suspend fun tarefas(estado: String?): List<TarefaOut> {
        val u = url("/v1/tarefas").newBuilder().apply { estado?.let { addQueryParameter("estado", it) } }.build()
        return executar(pedido(u)) { r -> lista(r.texto(), "tarefas", TarefaOut.serializer()) }
    }

    override suspend fun cancelarTarefa(id: String) = semCorpo(pedido("/v1/tarefas/${seg(id)}").delete())

    override suspend fun servidor(): JsonObject = executar(pedido("/v1/servidor")) { r ->
        JsonAyanami.parseToJsonElement(r.texto()).jsonObject
    }

    override suspend fun preferencias(p: Preferencias) = semCorpo(
        pedido("/v1/dispositivo/preferencias").put(json(JsonAyanami.encodeToJsonElement(Preferencias.serializer(), p))),
    )

    /** Revoga o token na Ayanami; o cofre é apagado mesmo se ela estiver fora. */
    override suspend fun sair() {
        try {
            semCorpo(pedido("/v1/dispositivo").delete())
        } finally {
            cofre.apagar()
        }
    }

    override suspend fun assinarPush(endpoint: String, p256dh: String, auth: String) {
        val corpo = buildJsonObject {
            put("endpoint", endpoint)
            put("expirationTime", null as String?)
            putJsonObject("keys") { put("p256dh", p256dh); put("auth", auth) }
            put("tipo", "unifiedpush")
        }
        semCorpo(pedido("/v1/push/assinar").post(json(corpo)))
    }

    override suspend fun appVersao(): VersaoApp? = executar(pedido("/v1/app/versao"), aceita = setOf(404)) { r ->
        if (r.code == 404) null else JsonAyanami.decodeFromString(VersaoApp.serializer(), r.texto())
    }

    override suspend fun baixarApk(destino: File, aPartirDe: Long): Long = baixar(url("/v1/app/apk"), destino, aPartirDe)

    override suspend fun retratoVersao(): RetratoVersao? =
        executar(pedido("/v1/retrato/versao"), aceita = setOf(404)) { r ->
            if (r.code == 404) null else JsonAyanami.decodeFromString(RetratoVersao.serializer(), r.texto())
        }

    override suspend fun baixarRetrato(lado: Int, destino: File, aPartirDe: Long): Long =
        baixar(url("/v1/retrato/pacote").newBuilder().addQueryParameter("lado", lado.toString()).build(), destino, aPartirDe)

    override suspend fun baixarModelos(destino: File): Long = baixar(url("/v1/retrato/modelos"), destino, 0)

    // --- miúdos ---------------------------------------------------------------------------

    private fun basePareada(): HttpUrl? = basePendente ?: cofre.ler(Cofre.BASE)?.toHttpUrlOrNull()

    private fun url(caminho: String): HttpUrl {
        val base = basePareada() ?: throw ErroAyanami.NaoAutorizado()
        return base.resolve(caminho) ?: throw recusado()
    }

    private fun pedido(caminho: String, autenticar: Boolean = true): Request.Builder = pedido(url(caminho), autenticar)

    private fun pedido(u: HttpUrl, autenticar: Boolean = true): Request.Builder = Request.Builder().url(u).apply {
        if (autenticar) cabecalhos().forEach { (k, v) -> header(k, v) }
    }

    private suspend fun aceitarTurno(corpo: RequestBody): TurnoAceito =
        executar(pedido("/v1/turno").post(corpo)) { r -> JsonAyanami.decodeFromString(TurnoAceito.serializer(), r.texto()) }

    private suspend fun semCorpo(req: Request.Builder) = executar(req) { }

    private fun <T> lista(texto: String, chave: String, s: kotlinx.serialization.KSerializer<T>): List<T> {
        val arr = JsonAyanami.parseToJsonElement(texto).jsonObject[chave]?.jsonArray ?: return emptyList()
        return JsonAyanami.decodeFromJsonElement(ListSerializer(s), arr)
    }

    /** Faz a chamada, traduz falhas em [ErroAyanami] e entrega a resposta 2xx (ou de [aceita]) a [ler]. */
    private suspend fun <T> executar(
        req: Request.Builder,
        cliente: OkHttpClient = http,
        aceita: Set<Int> = emptySet(),
        ler: (Response) -> T,
    ): T {
        val resp = try {
            cliente.newCall(req.build()).aguardar()
        } catch (e: HostRecusado) {
            throw recusado()
        } catch (e: IOException) {
            throw ErroAyanami.SemConexao(Conexao.AYANAMI_FORA)
        }
        return resp.use { r ->
            if (!r.isSuccessful && r.code !in aceita) throw erroDe(r)
            try {
                withContext(io) { ler(r) }
            } catch (e: IOException) {
                throw ErroAyanami.SemConexao(Conexao.AYANAMI_FORA)
            } catch (e: kotlinx.serialization.SerializationException) {
                throw ErroAyanami.Http(r.code, "corpo_invalido", "A Ayanami respondeu algo que o app não entende.")
            } catch (e: IllegalArgumentException) {
                throw ErroAyanami.Http(r.code, "corpo_invalido", "A Ayanami respondeu algo que o app não entende.")
            }
        }
    }

    private fun erroDe(r: Response): ErroAyanami {
        if (r.code == 401) {
            cofre.apagar()
            avisosMut.tryEmit(AvisoSessao.IrParaParear)
            return ErroAyanami.NaoAutorizado()
        }
        val codigo = runCatching {
            val o = JsonAyanami.parseToJsonElement(r.peekBody(4096).string()).jsonObject
            (o["erro"] ?: o["detail"])?.jsonPrimitive?.contentOrNull
        }.getOrNull().orEmpty()
        return ErroAyanami.Http(r.code, codigo, ErroAyanami.frase(r.code, codigo))
    }

    /** `Range: bytes=a-` se já há [aPartirDe] bytes; `206` anexa, `200` reescreve. Devolve o tamanho final. */
    private suspend fun baixar(u: HttpUrl, destino: File, aPartirDe: Long): Long {
        val inicio = if (aPartirDe > 0 && destino.length() >= aPartirDe) aPartirDe else 0L
        val req = pedido(u).apply { if (inicio > 0) header("Range", "bytes=$inicio-") }
        return executar(req) { r ->
            val desde = if (r.code == 206) inicio else 0L
            destino.parentFile?.mkdirs()
            RandomAccessFile(destino, "rw").use { arq ->
                arq.setLength(desde)
                arq.seek(desde)
                val buf = ByteArray(64 * 1024)
                r.body.byteStream().use { ent ->
                    while (true) {
                        val n = ent.read(buf)
                        if (n < 0) break
                        arq.write(buf, 0, n)
                    }
                }
            }
            destino.length()
        }
    }

    private fun Response.texto(): String = body.string()

    private fun seg(s: String): String = HttpUrl.Builder().scheme("https").host("x").addPathSegment(s).build().encodedPath.drop(1)

    private fun json(o: kotlinx.serialization.json.JsonElement): RequestBody = o.toString().toRequestBody(JSON)

    private fun recusado() = ErroAyanami.Http(0, "host_recusado", "Endereço da Ayanami recusado: só HTTPS no tailnet pareado.")

    private suspend fun Call.aguardar(): Response = suspendCancellableCoroutine { cont ->
        cont.invokeOnCancellation { cancel() }
        enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = cont.resumeWithException(e)
            override fun onResponse(call: Call, response: Response) {
                if (cont.isActive) cont.resume(response) else response.close()
            }
        })
    }

    private companion object {
        val JSON = "application/json; charset=utf-8".toMediaType()
        val OGG = "audio/ogg;codecs=opus".toMediaType()
    }
}
