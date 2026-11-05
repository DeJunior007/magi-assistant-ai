package br.com.dekasis.condessa.estado

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.io.File
import java.time.Instant
import java.time.ZoneId
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull
import kotlinx.serialization.json.put

enum class Quem(val chave: String) { PEDRO("pedro"), CONDESSA("condessa") }

data class LinhaHistorico(val tMs: Long, val quem: Quem, val texto: String)

/**
 * Histórico do dia (R3.7, spec §8.2): `<dir>/<AAAA-MM-DD>.jsonl`, só texto. Arquivo de outro dia é
 * apagado na 1ª abertura do dia (o `Grafo` chama [limpar] ao montar), a cada [registrar] e pelo
 * [TrabalhoMeiaNoite]. Relógio e fuso injetados. dono: A4.4.
 */
class Historico(
    private val dir: File,
    private val relogio: () -> Long,
    private val zona: () -> ZoneId = { ZoneId.systemDefault() },
) {
    @Synchronized
    fun registrar(quem: Quem, texto: String) {
        val t = texto.trim()
        if (t.isEmpty()) return
        val agora = relogio()
        limpar(agora)
        dir.mkdirs()
        val linha = buildJsonObject {
            put("t", agora)
            put("quem", quem.chave)
            put("texto", t)
        }
        arquivo(agora).appendText("$linha\n")
    }

    /** As linhas de hoje, na ordem; linha ilegível é pulada. */
    @Synchronized
    fun hoje(): List<LinhaHistorico> {
        val agora = relogio()
        limpar(agora)
        val f = arquivo(agora)
        if (!f.exists()) return emptyList()
        return f.readLines().mapNotNull(::ler)
    }

    /** Apaga todo `.jsonl` que não é o de hoje; devolve quantos apagou. */
    @Synchronized
    fun limpar(agora: Long = relogio()): Int {
        val manter = arquivo(agora).name
        val velhos = dir.listFiles { f -> f.isFile && f.name.endsWith(".jsonl") && f.name != manter } ?: return 0
        return velhos.count { it.delete() }
    }

    fun arquivo(agora: Long = relogio()): File = File(dir, "${dia(agora, zona())}.jsonl")

    private fun ler(linha: String): LinhaHistorico? = runCatching {
        val o = Json.parseToJsonElement(linha).jsonObject
        val quem = Quem.entries.first { it.chave == o["quem"]?.jsonPrimitive?.contentOrNull }
        LinhaHistorico(o["t"]!!.jsonPrimitive.longOrNull!!, quem, o["texto"]!!.jsonPrimitive.content)
    }.getOrNull()

    companion object {
        /** `AAAA-MM-DD` no fuso dado. */
        fun dia(ms: Long, zona: ZoneId): String = Instant.ofEpochMilli(ms).atZone(zona).toLocalDate().toString()

        /** Quanto falta para a próxima meia-noite local. */
        fun msAteMeiaNoite(agoraMs: Long, zona: ZoneId): Long {
            val agora = Instant.ofEpochMilli(agoraMs).atZone(zona)
            val meiaNoite = agora.toLocalDate().plusDays(1).atStartOfDay(zona)
            return meiaNoite.toInstant().toEpochMilli() - agoraMs
        }

        fun doAparelho(context: Context, relogio: () -> Long = System::currentTimeMillis): Historico =
            Historico(File(context.filesDir, "historico"), relogio)
    }
}

/**
 * Leva a conversa da [MaquinaCondessa] ao histórico: a fala do Pedro quando aparece (nova), a dela
 * quando o turno volta a `DORMINDO` com legenda. Inclui as frases de erro que a legenda mostra
 * ("Ela não respondeu…"): o histórico é o que esteve na tela. dono: A4.4.
 */
class AcompanhaHistorico(private val historico: Historico) {
    private var anterior: UiEstado? = null

    fun ver(s: UiEstado) {
        val a = anterior
        anterior = s
        if (s.falaPedro.isNotBlank() && s.falaPedro != a?.falaPedro) historico.registrar(Quem.PEDRO, s.falaPedro)
        val fechou = s.condessa == EstadoCondessa.DORMINDO && a != null && a.condessa != EstadoCondessa.DORMINDO
        if (fechou && s.legenda.isNotBlank()) historico.registrar(Quem.CONDESSA, s.legenda)
    }
}

suspend fun Historico.acompanhar(estado: Flow<UiEstado>) {
    val a = AcompanhaHistorico(this)
    estado.collect { a.ver(it) }
}

/** Apaga o histórico do dia anterior (R3.7): periódico de 24 h a partir da próxima meia-noite. dono: A4.4. */
class TrabalhoMeiaNoite(contexto: Context, params: WorkerParameters) : CoroutineWorker(contexto, params) {
    override suspend fun doWork(): Result {
        Historico.doAparelho(applicationContext).limpar()
        return Result.success()
    }

    companion object {
        const val NOME = "historico-meia-noite"

        fun agendar(context: Context, agoraMs: Long = System.currentTimeMillis()) {
            // +1 min: o periódico não é exato; cair antes da virada não apagaria nada.
            val atraso = Historico.msAteMeiaNoite(agoraMs, ZoneId.systemDefault()) + 60_000
            val req = PeriodicWorkRequestBuilder<TrabalhoMeiaNoite>(24, TimeUnit.HOURS)
                .setInitialDelay(atraso, TimeUnit.MILLISECONDS)
                .build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(NOME, ExistingPeriodicWorkPolicy.KEEP, req)
        }
    }
}
