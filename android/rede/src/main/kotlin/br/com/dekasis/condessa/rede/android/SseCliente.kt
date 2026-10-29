package br.com.dekasis.condessa.rede.android

import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.EventoSse
import br.com.dekasis.condessa.rede.logica.FonteEventos
import br.com.dekasis.condessa.rede.logica.ParserSse
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.channels.ProducerScope
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.channelFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Call
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request

/**
 * `GET /v1/eventos` (spec §5.3, R9.4): lê com [ParserSse], reconecta com `Last-Event-ID` esperando
 * 1, 2, 4, 8, 16, 30 s (teto; zera depois de uma conexão que entregou algo) e a vigia de `ping`:
 * [vigiaMs] sem nenhum byte → derruba e reconecta (read timeout do OkHttp). `ping` não é emitido.
 * 401 encerra o fluxo com [ErroAyanami.NaoAutorizado]; não pareado ([url] `null`) encerra vazio.
 * Só roda com o app visível (RNF-C9): quem coleta cancela ao ir para o fundo. dono: A1.2.
 */
class SseCliente(
    http: OkHttpClient,
    private val url: () -> HttpUrl?,
    private val cabecalhos: () -> Map<String, String>,
    private val dormir: suspend (Long) -> Unit = { delay(it) },
    vigiaMs: Long = VIGIA_MS,
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : FonteEventos {

    companion object {
        const val VIGIA_MS = 45_000L
        val ESPERAS = longArrayOf(1_000, 2_000, 4_000, 8_000, 16_000, 30_000)

        /** Espera antes da reconexão de número [falhas] (0 = primeira). */
        fun espera(falhas: Int): Long = ESPERAS[falhas.coerceIn(0, ESPERAS.size - 1)]

        /** Com o cliente (e a guarda de host) da [ApiAyanami] e a base pareada do [cofre]. */
        fun daApi(api: ApiAyanami, cofre: Cofre): SseCliente = SseCliente(
            http = api.http,
            url = { cofre.ler(Cofre.BASE)?.toHttpUrlOrNull()?.resolve("/v1/eventos") },
            cabecalhos = api::cabecalhos,
        )
    }

    private val sse: OkHttpClient = http.newBuilder()
        .readTimeout(vigiaMs, TimeUnit.MILLISECONDS)
        .callTimeout(0, TimeUnit.MILLISECONDS)
        .build()

    override fun eventos(ultimoId: String?): Flow<EventoSse> = channelFlow {
        val parser = ParserSse()
        var id = ultimoId
        var falhas = 0
        while (isActive) {
            val u = url() ?: return@channelFlow
            val req = Request.Builder().url(u).apply {
                cabecalhos().forEach { (k, v) -> header(k, v) }
                header("Accept", "text/event-stream")
                header("Cache-Control", "no-cache")
                id?.let { header("Last-Event-ID", it) }
            }.build()
            parser.reiniciar()
            val recebeu = conectar(sse.newCall(req), parser)
            parser.ultimoId?.let { id = it }
            if (recebeu) falhas = 0
            dormir(espera(falhas))
            falhas++
        }
    }

    /** Uma conexão até cair; `true` se chegou ao menos uma linha (evento, `ping` ou comentário). */
    private suspend fun ProducerScope<EventoSse>.conectar(call: Call, parser: ParserSse): Boolean = coroutineScope {
        var terminou = false
        // cancelar quem coleta fecha o socket (a leitura bloqueada no `io` acorda com IOException)
        val guarda = launch {
            try {
                awaitCancellation()
            } finally {
                if (!terminou) call.cancel()
            }
        }
        var recebeu = false
        try {
            withContext(io) {
                call.execute().use { r ->
                    if (r.code == 401) throw ErroAyanami.NaoAutorizado()
                    if (!r.isSuccessful) return@use
                    val fonte = r.body.source()
                    while (true) {
                        val l = fonte.readUtf8Line() ?: break
                        recebeu = true
                        val ev = parser.linha(l) ?: continue
                        if (ev.nome != "ping") send(ev)
                    }
                }
            }
        } catch (e: IOException) {
            // caiu, vigia estourou ou o servidor fechou: reconecta
        } finally {
            terminou = true
            guarda.cancel()
        }
        recebeu
    }
}
