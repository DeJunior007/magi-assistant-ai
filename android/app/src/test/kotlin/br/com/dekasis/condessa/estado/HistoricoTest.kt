package br.com.dekasis.condessa.estado

import br.com.dekasis.condessa.rede.logica.Conexao
import java.io.File
import java.nio.file.Files
import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** CA-M26 e o acompanhamento da máquina, em JVM puro (relógio e fuso falsos). */
class HistoricoTest {
    private val zona = ZoneId.of("America/Sao_Paulo")
    private lateinit var dir: File
    private var agora = ms(2026, 11, 5, 22, 0)
    private lateinit var h: Historico

    private fun ms(a: Int, m: Int, d: Int, hh: Int, mm: Int) = ZonedDateTime.of(a, m, d, hh, mm, 0, 0, zona).toInstant().toEpochMilli()

    @Before fun montar() {
        dir = Files.createTempDirectory("historico").toFile()
        h = Historico(dir, { agora }, { zona })
    }

    @After fun desmontar() {
        dir.deleteRecursively()
    }

    @Test fun `CA-M26 virada de dia apaga o arquivo anterior`() {
        h.registrar(Quem.PEDRO, "que horas são")
        h.registrar(Quem.CONDESSA, "Dez da noite.")
        val ontem = File(dir, "2026-11-05.jsonl")
        assertTrue(ontem.exists())
        assertEquals(2, h.hoje().size)

        agora = ms(2026, 11, 6, 0, 1)
        assertEquals(emptyList<LinhaHistorico>(), h.hoje())
        assertFalse(ontem.exists())
        h.registrar(Quem.PEDRO, "bom dia")
        assertEquals(listOf("2026-11-06.jsonl"), dir.list()!!.toList())
    }

    @Test fun `limpar da meia-noite apaga o de outro dia e mantém o de hoje`() {
        h.registrar(Quem.PEDRO, "oi")
        File(dir, "2026-11-03.jsonl").writeText("{}\n")
        File(dir, "2026-11-04.jsonl").writeText("{}\n")
        assertEquals(2, h.limpar())
        assertEquals(listOf("2026-11-05.jsonl"), dir.list()!!.toList())
    }

    @Test fun `linhas na ordem, só texto, vazio ignorado e linha ilegível pulada`() {
        h.registrar(Quem.PEDRO, "  liga a TV  ")
        h.registrar(Quem.CONDESSA, "   ")
        agora += 1_000
        h.registrar(Quem.CONDESSA, "Ligada.")
        h.arquivo().appendText("lixo\n")
        val l = h.hoje()
        assertEquals(listOf(Quem.PEDRO to "liga a TV", Quem.CONDESSA to "Ligada."), l.map { it.quem to it.texto })
        assertEquals(agora, l[1].tMs)
    }

    @Test fun `meia-noite local`() {
        assertEquals(2 * 3_600_000L, Historico.msAteMeiaNoite(ms(2026, 11, 5, 22, 0), zona))
        assertEquals("2026-11-05", Historico.dia(ms(2026, 11, 5, 23, 59), zona))
    }

    private fun ui(c: EstadoCondessa, legenda: String = "", fala: String = "") =
        UiEstado(c, if (c == EstadoCondessa.DORMINDO) null else "t1", Modo.PC, Conexao.OK, legenda, fala, null, false)

    @Test fun `acompanha a máquina - fala do Pedro ao aparecer, a dela ao dormir`() {
        val a = AcompanhaHistorico(h)
        a.ver(ui(EstadoCondessa.DORMINDO))
        a.ver(ui(EstadoCondessa.OUVINDO))
        a.ver(ui(EstadoCondessa.PENSANDO, fala = "liga a TV"))
        a.ver(ui(EstadoCondessa.FALANDO, legenda = "Lig", fala = "liga a TV"))
        a.ver(ui(EstadoCondessa.FALANDO, legenda = "Ligada.", fala = "liga a TV"))
        a.ver(ui(EstadoCondessa.DORMINDO, legenda = "Ligada.", fala = "liga a TV"))
        a.ver(ui(EstadoCondessa.DORMINDO, legenda = "Ligada.", fala = "liga a TV")) // repetido: nada
        // Mesma frase no turno seguinte conta de novo (o Acordar zera a fala).
        a.ver(ui(EstadoCondessa.OUVINDO))
        a.ver(ui(EstadoCondessa.PENSANDO, fala = "liga a TV"))
        a.ver(ui(EstadoCondessa.DORMINDO, legenda = "Ela não respondeu; tenta de novo?", fala = "liga a TV"))
        assertEquals(
            listOf(
                Quem.PEDRO to "liga a TV",
                Quem.CONDESSA to "Ligada.",
                Quem.PEDRO to "liga a TV",
                Quem.CONDESSA to "Ela não respondeu; tenta de novo?",
            ),
            h.hoje().map { it.quem to it.texto },
        )
    }
}
