package br.com.dekasis.condessa.push

import br.com.dekasis.condessa.rede.logica.Card
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M21 (núcleo JVM do `ReceptorPush`) e a recaída do CA-M22 (decisão de agendamento). */
class RoteadorPushTest {

    private class NotificadorFalso : Notificador {
        val porChave = linkedMapOf<String, Aviso>()
        var chamadas = 0
        override fun mostrar(aviso: Aviso) {
            chamadas++
            porChave[aviso.chave] = aviso
        }
    }

    private fun payload(tipo: String, id: String, tag: String? = null, extra: String = "") =
        """{"v":1,"tipo":"$tipo","id":"$id","titulo":"T $id","resumo":"R $id","url":"/app/#/x/$id",""" +
            (tag?.let { "\"tag\":\"$it\"," } ?: "") + """"ts":"2026-10-29T12:00:00Z"$extra}"""

    private var visivel = false
    private val notif = NotificadorFalso()
    private val roteador = RoteadorPush(notif, { visivel }, DedupeAvisos())

    @Test
    fun `cada tipo vai ao canal certo com a importancia da spec`() {
        val esperado = mapOf(
            "confirma" to Importancia.ALTA, "lembrete" to Importancia.ALTA, "tarefa" to Importancia.PADRAO,
            "monitor" to Importancia.PADRAO, "operacao" to Importancia.PADRAO, "noticia" to Importancia.BAIXA,
        )
        esperado.keys.forEachIndexed { i, tipo -> assertTrue(roteador.receber(payload(tipo, "e$i").toByteArray())) }
        esperado.keys.forEachIndexed { i, tipo ->
            val a = notif.porChave.getValue("e$i")
            assertEquals(tipo, a.canal.id)
            assertEquals(esperado[tipo], a.canal.importancia)
            assertEquals("T e$i", a.titulo)
            assertEquals("R e$i", a.texto)
            assertEquals("/app/#/x/e$i", a.url)
        }
    }

    @Test
    fun `confirma nao tem acoes e tipo desconhecido cai em operacao`() {
        roteador.receber(payload("confirma", "c1", extra = ""","urgencia":"high"""").toByteArray())
        assertTrue(notif.porChave.getValue("c1").acoes.isEmpty())
        roteador.receber(payload("novidade", "n1").toByteArray())
        assertEquals(Canal.OPERACAO, notif.porChave.getValue("n1").canal)
    }

    @Test
    fun `mesma tag substitui`() {
        roteador.receber(payload("tarefa", "a", tag = "tarefa-9").toByteArray())
        roteador.receber(payload("tarefa", "b", tag = "tarefa-9").toByteArray())
        assertEquals(2, notif.chamadas)
        assertEquals(1, notif.porChave.size)
        assertEquals("T b", notif.porChave.getValue("tarefa-9").titulo)
    }

    @Test
    fun `app visivel nao notifica e id repetido nao notifica duas vezes`() {
        visivel = true
        assertFalse(roteador.receber(payload("tarefa", "v1").toByteArray()))
        visivel = false
        assertFalse(roteador.receber(payload("tarefa", "v1").toByteArray())) // o SSE já entregou
        assertTrue(roteador.receber(payload("tarefa", "x1").toByteArray()))
        assertFalse(roteador.receber(payload("tarefa", "x1").toByteArray()))
        assertEquals(1, notif.chamadas)
    }

    @Test
    fun `payload invalido nao notifica`() {
        assertFalse(roteador.receber("nao é json".toByteArray()))
        assertFalse(roteador.receber("""{"tipo":"tarefa"}""".toByteArray()))
        assertNull(PayloadAyanami.ler(ByteArray(0)))
    }

    @Test
    fun `lru esquece o mais antigo`() {
        val d = DedupeAvisos(2)
        assertTrue(d.marcar("a")); assertTrue(d.marcar("b")); assertTrue(d.marcar("c"))
        assertTrue(d.marcar("a"))
        assertFalse(d.marcar("c"))
    }

    private class AgendadorFalso : Agendador {
        val agendados = mutableMapOf<String, Pair<Long, Boolean>>()
        val cancelados = mutableListOf<String>()
        override fun agendarPeriodico(nome: String, periodoMin: Long, exigeRede: Boolean) {
            agendados[nome] = periodoMin to exigeRede
        }
        override fun cancelar(nome: String) {
            agendados.remove(nome); cancelados += nome
        }
    }

    @Test
    fun `sem distribuidor agenda 30 min com rede e com distribuidor nao`() {
        val ag = AgendadorFalso()
        RecaidaAvisos.ajustar(emptyList(), ag)
        assertEquals(30L to true, ag.agendados[RecaidaAvisos.NOME])
        RecaidaAvisos.ajustar(listOf("io.heckel.ntfy"), ag)
        assertTrue(ag.agendados.isEmpty())
        assertEquals(listOf(RecaidaAvisos.NOME), ag.cancelados)
    }

    @Test
    fun `feed - primeira vez so marca, depois avisa tarefa e noticia novas`() {
        val cards = listOf(
            Card("tarefa", "Pesquisa", "ok", "2026-10-29T10:00:00Z", ref = "t1"),
            Card("noticia", "Manchete", "", "2026-10-29T11:00:00Z"),
        )
        val r0 = FiltroFeed.novos(cards, null)
        assertTrue(r0.avisos.isEmpty())
        assertEquals("2026-10-29T11:00:00Z", r0.marca)

        val depois = cards + listOf(
            Card("monitor", "Disco", "", "2026-10-29T12:00:00Z"),
            Card("tarefa", "Outra", "", "2026-10-29T12:30:00Z", ref = "t2"),
        )
        val r1 = FiltroFeed.novos(depois, r0.marca)
        assertEquals(listOf("Outra"), r1.avisos.map { it.titulo })
        assertEquals("/app/#/tarefas/t2", r1.avisos.single().url)
        assertEquals("tarefa-t2", r1.avisos.single().chave)
        assertEquals("2026-10-29T12:30:00Z", r1.marca)
        assertTrue(FiltroFeed.novos(emptyList(), r1.marca).let { it.avisos.isEmpty() && it.marca == r1.marca })
    }
}
