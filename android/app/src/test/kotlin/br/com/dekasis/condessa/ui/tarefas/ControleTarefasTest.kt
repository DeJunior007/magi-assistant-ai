package br.com.dekasis.condessa.ui.tarefas

import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.TarefaOut
import br.com.dekasis.condessa.ui.gaveta.ClienteGavetaFalso
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** R5.3: grupos por estado, progresso, detalhe e cancelar. */
class ControleTarefasTest {
    private fun t(id: String, estado: String, p: Int? = null) =
        TarefaOut(id, "pesquisa", "T $id", estado, p, null, "celular", "2026-11-05T10:00:00Z", "2026-11-05T10:00:00Z", null, null)

    @Test fun gruposNaOrdemDaTela() {
        val g = ControleTarefas.porEstado(listOf(t("a", "ok"), t("b", "rodando"), t("c", "na_fila"), t("d", "estranho"), t("e", "rodando")))
        assertEquals(listOf("rodando", "na_fila", "ok", "outros"), g.map { it.estado })
        assertEquals(listOf("b", "e"), g[0].tarefas.map { it.id })
    }

    @Test fun progressoECancelavel() {
        assertEquals(0.4f, ControleTarefas.fracao(t("a", "rodando", 40))!!, 0.001f)
        assertEquals(1f, ControleTarefas.fracao(t("a", "rodando", 140))!!, 0.001f)
        assertNull(ControleTarefas.fracao(t("a", "rodando")))
        assertTrue(ControleTarefas.podeCancelar(t("a", "na_fila")))
        assertFalse(ControleTarefas.podeCancelar(t("a", "ok")))
    }

    @Test fun cancelarChamaDeleteERecarrega() = runTest {
        var n = 0
        val c = ClienteGavetaFalso().apply { lista = { n++; listOf(t("a", "rodando")) } }
        val k = ControleTarefas(c)
        k.carregar()
        assertEquals("a", k.detalhe("a")?.id)
        k.cancelar("a")
        assertEquals(listOf("a"), c.cancelados)
        assertEquals(2, n)
    }

    @Test fun cancelar409JaTerminou() = runTest {
        val c = ClienteGavetaFalso().apply { aoCancelar = { throw ErroAyanami.Http(409, "", "x") } }
        val k = ControleTarefas(c)
        k.cancelar("a")
        assertEquals(ControleTarefas.JA_TERMINOU, k.estado.value.aviso)
    }
}
