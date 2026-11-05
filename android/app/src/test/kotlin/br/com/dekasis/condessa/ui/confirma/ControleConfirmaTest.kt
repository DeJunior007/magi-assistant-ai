package br.com.dekasis.condessa.ui.confirma

import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.ui.gaveta.ClienteGavetaFalso
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** R3.5: dois toques em 3 s; `410` e `expira_em` → "expirou"; nunca aceita sozinho. */
class ControleConfirmaTest {
    private var agora = 1_000_000L
    private val c = ClienteGavetaFalso()
    private val k = ControleConfirma(c) { agora }

    @Test fun recebeDoSseEMostraADescricao() {
        val id = k.receber("""{"pedido":"01J","descricao":"Desligar a TV da sala?","origem":"mcp"}""")
        assertEquals("01J", id)
        k.abrir("01J")
        assertEquals("Desligar a TV da sala?", k.cartao.value?.descricao)
        assertEquals(FaseConfirma.AGUARDANDO, k.cartao.value?.fase)
        assertNull(k.receber("não é json"))
    }

    @Test fun doPushSoComOId() {
        k.abrir("01X")
        assertEquals(ControleConfirma.DESCRICAO_SEM_TEXTO, k.cartao.value?.descricao)
    }

    @Test fun umToqueNaoConfirma() = runTest {
        k.abrir("01J")
        k.tocarConfirmar()
        assertEquals(FaseConfirma.ARMADO, k.cartao.value?.fase)
        assertTrue(c.confirmacoes.isEmpty())
        agora += 3_001
        k.desarmar()
        assertEquals(FaseConfirma.AGUARDANDO, k.cartao.value?.fase)
        k.tocarConfirmar()
        assertTrue(c.confirmacoes.isEmpty())
    }

    @Test fun doisToquesEm3sConfirmam() = runTest {
        k.abrir("01J")
        k.tocarConfirmar()
        agora += 2_500
        k.tocarConfirmar()
        assertEquals(listOf("01J" to true), c.confirmacoes)
        assertEquals(FaseConfirma.CONFIRMADO, k.cartao.value?.fase)
        k.tocarConfirmar()
        assertEquals(1, c.confirmacoes.size)
    }

    @Test fun http410Expirou() = runTest {
        c.aoConfirmar = { throw ErroAyanami.Http(410, "", "Isso expirou.") }
        k.abrir("01J")
        k.tocarConfirmar()
        k.tocarConfirmar()
        assertEquals(FaseConfirma.EXPIROU, k.cartao.value?.fase)
        assertEquals("expirou", k.cartao.value?.aviso)
    }

    @Test fun expiraEmVencidoNemChama() = runTest {
        k.receber("""{"pedido":"01J","descricao":"x","expira_em":"1970-01-01T00:16:00Z"}""") // 960 000 ms
        k.abrir("01J")
        assertEquals(FaseConfirma.EXPIROU, k.cartao.value?.fase)
        k.tocarConfirmar()
        k.tocarConfirmar()
        assertTrue(c.confirmacoes.isEmpty())
    }

    @Test fun recusarMandaFalse() = runTest {
        k.abrir("01J")
        k.recusar()
        assertEquals(listOf("01J" to false), c.confirmacoes)
        assertEquals(FaseConfirma.RECUSADO, k.cartao.value?.fase)
    }
}
