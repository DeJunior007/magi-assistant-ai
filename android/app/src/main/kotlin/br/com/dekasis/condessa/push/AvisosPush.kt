package br.com.dekasis.condessa.push

import br.com.dekasis.condessa.rede.logica.Card
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject

/**
 * Notificação a mostrar. `chave` = `tag` (mesma tag substitui) ou o `id`; `acoes` fica sempre vazio
 * no MVP — `confirma` não tem botão "Confirmar" (DS17), abre o card pela `url`.
 */
data class Aviso(
    val id: String,
    val canal: Canal,
    val titulo: String,
    val texto: String,
    val chave: String,
    val url: String?,
    val acoes: List<String> = emptyList(),
)

/** Porta de saída: o Android usa o `NotificationManager`; o teste, um mapa. */
fun interface Notificador {
    fun mostrar(aviso: Aviso)
}

/** LRU dos `id` de evento já entregues (spec §6: 200). O SSE também marca aqui (R7.4). */
class DedupeAvisos(private val capacidade: Int = 200) {
    private val vistos = object : LinkedHashMap<String, Unit>(capacidade, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Unit>?) = size > capacidade
    }

    /** `true` se o `id` é novo (e passa a ser visto). */
    @Synchronized
    fun marcar(id: String): Boolean = vistos.put(id, Unit) == null

    companion object {
        /** Compartilhado no processo entre o push e o SSE. */
        val global = DedupeAvisos()
    }
}

/** Payload da Ayanami §15 (`v`, `tipo`, `id`, `titulo`, `resumo`, `url`, `tag`, `ts`; extras ignorados). */
object PayloadAyanami {
    private val json = Json { ignoreUnknownKeys = true }

    fun ler(bytes: ByteArray): Aviso? = runCatching {
        val o = json.parseToJsonElement(bytes.decodeToString()).jsonObject
        val tipo = o.texto("tipo") ?: return null
        val id = o.texto("id") ?: return null
        Aviso(
            id = id,
            canal = Canais.doTipo(tipo),
            titulo = o.texto("titulo")?.take(40) ?: "Condessa",
            texto = o.texto("resumo")?.take(120) ?: "",
            chave = o.texto("tag") ?: id,
            url = o.texto("url"),
        )
    }.getOrNull()

    private fun JsonObject.texto(k: String): String? =
        (this[k] as? JsonPrimitive)?.takeIf { it.isString }?.content?.takeIf { it.isNotBlank() }
}

/**
 * Núcleo do [ReceptorPush] (CA-M21): payload já em claro → [Aviso] no canal do `tipo`. Com o app
 * visível não notifica (o SSE entrega) mas marca o `id`; `id` repetido não notifica de novo.
 */
class RoteadorPush(
    private val notificador: Notificador,
    private val appVisivel: () -> Boolean,
    private val dedupe: DedupeAvisos = DedupeAvisos.global,
) {
    /** `true` se notificou. */
    fun receber(claro: ByteArray): Boolean {
        val aviso = PayloadAyanami.ler(claro) ?: return false
        if (!dedupe.marcar(aviso.id) || appVisivel()) return false
        notificador.mostrar(aviso)
        return true
    }
}

/**
 * Núcleo do [TrabalhoAvisos]: dos cards do `GET /v1/feed?n=10`, os `tarefa`/`noticia` mais novos que a
 * marca. Sem marca (1ª execução) só grava a marca — não despeja o histórico.
 */
object FiltroFeed {
    private val tipos = setOf("tarefa", "noticia")

    data class Resultado(val avisos: List<Aviso>, val marca: String?)

    fun novos(cards: List<Card>, marca: String?): Resultado {
        val maisNovo = cards.maxOfOrNull { it.ts }?.let { if (marca == null || it > marca) it else marca } ?: marca
        if (marca == null) return Resultado(emptyList(), maisNovo)
        val avisos = cards.filter { it.tipo in tipos && it.ts > marca }.sortedBy { it.ts }.map { c ->
            val id = "feed-${c.tipo}-${c.ref ?: c.ts}"
            Aviso(
                id = id,
                canal = Canais.doTipo(c.tipo),
                titulo = c.titulo.take(40),
                texto = c.resumo.take(120),
                chave = c.ref?.let { "${c.tipo}-$it" } ?: id,
                url = if (c.tipo == "tarefa" && c.ref != null) "/app/#/tarefas/${c.ref}" else null,
            )
        }
        return Resultado(avisos, maisNovo)
    }
}

/** Decisão de agendamento da recaída (CA-M22): só sem distribuidor UnifiedPush. */
interface Agendador {
    fun agendarPeriodico(nome: String, periodoMin: Long, exigeRede: Boolean)
    fun cancelar(nome: String)
}

object RecaidaAvisos {
    const val NOME = "condessa-avisos"
    const val PERIODO_MIN = 30L

    fun ajustar(distribuidores: List<String>, agendador: Agendador) {
        if (distribuidores.isEmpty()) agendador.agendarPeriodico(NOME, PERIODO_MIN, exigeRede = true)
        else agendador.cancelar(NOME)
    }
}
