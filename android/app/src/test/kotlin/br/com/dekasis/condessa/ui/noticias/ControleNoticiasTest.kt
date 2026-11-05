package br.com.dekasis.condessa.ui.noticias

import br.com.dekasis.condessa.rede.logica.Card
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.ui.gaveta.ClienteGavetaFalso
import java.io.File
import kotlin.io.path.createTempDirectory
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** R5.2: paginação por `antes=`, 1ª página em cache, `N` = cards depois da última visita. */
class ControleNoticiasTest {
    private val pasta: File = createTempDirectory("feed").toFile()
    private fun card(min: Int) = Card("noticia", "t$min", "r", "2026-11-05T10:${"%02d".format(min)}:00Z")
    private val pagina1 = (59 downTo 30).map(::card) // 30 cards: há mais
    private val pagina2 = (29 downTo 20).map(::card)

    @After fun limpar() {
        pasta.deleteRecursively()
    }

    private fun cliente() = ClienteGavetaFalso().apply { paginas = { antes -> if (antes == null) pagina1 else pagina2 } }

    @Test fun paginaPeloTsDoUltimo() = runTest {
        val c = cliente()
        val k = ControleNoticias(c, pasta)
        k.abrir()
        k.mais()
        assertEquals(listOf(null, "2026-11-05T10:30:00Z"), c.feeds)
        assertEquals(40, k.estado.value.cards.size)
        assertTrue(k.estado.value.fim)
        k.mais()
        assertEquals(2, c.feeds.size)
    }

    @Test fun primeiraPaginaEmCacheSemRede() = runTest {
        ControleNoticias(cliente(), pasta).abrir()
        assertTrue(File(pasta, "feed.json").isFile)
        val fora = ClienteGavetaFalso().apply { paginas = { throw ErroAyanami.SemConexao(br.com.dekasis.condessa.rede.logica.Conexao.SEM_REDE) } }
        val k = ControleNoticias(fora, pasta)
        k.abrir()
        assertEquals(30, k.estado.value.cards.size)
        assertTrue(k.estado.value.doCache)
        assertEquals("Sem conexão com a Ayanami.", k.estado.value.aviso)
    }

    @Test fun novosDesdeAUltimaVisita() = runTest {
        val k = ControleNoticias(cliente(), pasta)
        assertEquals(30, k.contarNovos()) // nunca visitou
        k.abrir()
        assertEquals("2026-11-05T10:59:00Z", k.lerVisita())
        assertEquals(0, k.contarNovos())
        assertEquals(2, ControleNoticias.novos(listOf(card(59), card(58), card(30)), "2026-11-05T10:57:00Z"))
        assertEquals(1, ControleNoticias.novos(listOf(card(59)), "2026-11-05T07:58:00-03:00"))
    }
}
