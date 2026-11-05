package br.com.dekasis.condessa.ui.telaa

import br.com.dekasis.condessa.estado.EstadoCondessa
import br.com.dekasis.condessa.estado.Evento
import br.com.dekasis.condessa.estado.Faixa
import br.com.dekasis.condessa.estado.MaquinaCondessa
import br.com.dekasis.condessa.estado.Modo
import br.com.dekasis.condessa.estado.UiEstado
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.Diagnostico
import br.com.dekasis.condessa.retrato.logica.EstadoRetrato
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M5 e CA-M6 no que roda em JVM: o que a tela mostra, sem renderizar (sem Robolectric offline). */
class ModeloTelaATest {
    private fun ui(
        condessa: EstadoCondessa = EstadoCondessa.DORMINDO,
        modo: Modo = Modo.DESCONHECIDO,
        conexao: Conexao = Conexao.OK,
        turno: String? = null,
        faixa: Faixa? = null,
        bloqueio: Boolean = false,
        falaPedro: String = "",
    ) = UiEstado(condessa, turno, modo, conexao, "", falaPedro, faixa, bloqueio)

    @Test
    fun `CA-M5 rotulos de estado e modo nos 4x3 casos`() {
        val estados = mapOf(
            EstadoCondessa.DORMINDO to "EM ESPERA",
            EstadoCondessa.OUVINDO to "OUVINDO",
            EstadoCondessa.PENSANDO to "PENSANDO",
            EstadoCondessa.FALANDO to "FALANDO",
        )
        val modos = mapOf(
            Modo.PC to RotuloModo("PC ● ONLINE", TomModo.OK),
            Modo.NUVEM to RotuloModo("NUVEM", TomModo.LILAS),
            Modo.DESCONHECIDO to RotuloModo("—", TomModo.SECUNDARIO),
        )
        var casos = 0
        for ((e, rotuloE) in estados) for ((m, rotuloM) in modos) {
            val u = ui(condessa = e, modo = m)
            assertEquals(rotuloE, rotuloEstado(u.condessa))
            assertEquals(rotuloM, rotuloModo(modoExibido(u, null)))
            casos++
        }
        assertEquals(12, casos)
    }

    @Test
    fun `CA-M5 botoes com 48 dp ou mais e descricao`() {
        BotaoTelaA.entries.forEach { assertTrue(it.name, it.ladoDp >= 48) }
        assertEquals("Segure para falar com a Condessa", BotaoTelaA.FALAR.descricao)
        assertEquals(88, BotaoTelaA.FALAR.ladoDp)
        listOf(BotaoTelaA.TECLADO, BotaoTelaA.GAVETA).forEach { assertFalse(it.descricao.isNullOrBlank()) }
    }

    @Test
    fun `R3_4 fora do turno o saude manda, dentro do turno o 202`() {
        assertEquals(Modo.NUVEM, modoExibido(ui(modo = Modo.PC), pcOnline = false))
        assertEquals(Modo.PC, modoExibido(ui(modo = Modo.DESCONHECIDO), pcOnline = true))
        assertEquals(Modo.PC, modoExibido(ui(modo = Modo.PC, turno = "t1"), pcOnline = false))
    }

    /** As faixas vêm da máquina real: o texto da spec §3.3 e o botão que ela pede. */
    private fun faixaDe(vararg eventos: Evento): FaixaVista? {
        val m = MaquinaCondessa { 0L }
        eventos.forEach(m::tratar)
        return faixaVista(m.estado.value.faixa)
    }

    @Test
    fun `CA-M6 uma faixa e uma acao por linha da tabela`() {
        assertEquals(FaixaVista("Sem internet.", null), faixaDe(Evento.MudouConexao(Conexao.SEM_REDE)))
        assertEquals(
            FaixaVista("Sem conexão com a Ayanami — ligue o Tailscale", AcaoFaixa.ABRIR_TAILSCALE),
            faixaDe(Evento.MudouConexao(Conexao.SEM_TAILSCALE)),
        )
        assertEquals(
            FaixaVista("A Ayanami não respondeu.", AcaoFaixa.TENTAR_DE_NOVO),
            faixaDe(Evento.MudouConexao(Conexao.AYANAMI_FORA)),
        )
        assertEquals(FaixaVista("Atualize para continuar.", AcaoFaixa.ATUALIZAR), faixaDe(Evento.Bloqueio(true)))
        // PC off: sem faixa, topo NUVEM.
        assertNull(faixaDe(Evento.MudouConexao(Conexao.OK)))
        assertEquals("NUVEM", rotuloModo(modoExibido(ui(), pcOnline = false)).texto)
        // Casa fora: nada na tela A; o texto é da TV.
        assertNull(faixaDe(Evento.MudouConexao(Conexao.CASA_FORA)))
        assertEquals("A casa está fora do ar (PC desligado ou magi-casa parado).", Diagnostico.faixa(Conexao.CASA_FORA))
        // Sem TV: a pílula.
        assertEquals("TV — parear", pilulas(emptyList(), 0).first().rotulo)
        // Sem arte: sem faixa, a silhueta é do Pintor.
        assertNull(faixaVista(null))
    }

    @Test
    fun `CA-M6 abrir Tailscale aponta para o pacote certo`() {
        assertEquals("com.tailscale.ipn", PACOTE_TAILSCALE)
        assertEquals("Abrir Tailscale", rotuloAcao(AcaoFaixa.ABRIR_TAILSCALE))
    }

    @Test
    fun `update manda na faixa, sobre a conexao`() {
        val f = faixaDe(Evento.MudouConexao(Conexao.SEM_REDE), Evento.Bloqueio(true))
        assertEquals(AcaoFaixa.ATUALIZAR, f?.acao)
    }

    @Test
    fun `voz fora sem conexao ou com bloqueio`() {
        assertTrue(vozHabilitada(ui()))
        assertFalse(vozHabilitada(ui(conexao = Conexao.SEM_REDE)))
        assertFalse(vozHabilitada(ui(bloqueio = true)))
    }

    @Test
    fun `na fila aparece no lugar da fala do Pedro`() {
        assertNull(falaVista(ui(), emptyList()))
        assertEquals(FalaVista("oi", false), falaVista(ui(falaPedro = "oi"), emptyList()))
        assertEquals(FalaVista("b", true), falaVista(ui(falaPedro = "oi"), listOf("a", "b")))
    }

    @Test
    fun `pilulas do brief`() {
        val p = pilulas(listOf("TV da sala"), 3)
        assertEquals(listOf("TV da sala", "Notícias · 3", "Tarefas"), p.map { it.rotulo })
        assertEquals(listOf("TV", "Notícias", "Tarefas"), pilulas(null, 0).map { it.rotulo })
    }

    @Test
    fun `retrato idle por 30 s depois do turno, depois dorme`() {
        assertEquals(EstadoRetrato.SLEEPING, estadoRetrato(EstadoCondessa.DORMINDO, null, 0))
        assertEquals(EstadoRetrato.IDLE, estadoRetrato(EstadoCondessa.DORMINDO, 1_000, 30_999))
        assertEquals(EstadoRetrato.SLEEPING, estadoRetrato(EstadoCondessa.DORMINDO, 1_000, 31_000))
        assertEquals(EstadoRetrato.LISTENING, estadoRetrato(EstadoCondessa.OUVINDO, 1_000, 2_000))
        assertEquals(EstadoRetrato.THINKING, estadoRetrato(EstadoCondessa.PENSANDO, null, 0))
        assertEquals(EstadoRetrato.SPEAKING, estadoRetrato(EstadoCondessa.FALANDO, null, 0))
    }

    @Test
    fun `gesto curto da dica, longo solta, arrastar cancela e nao solta depois`() {
        var t = 0L
        val g = GestoFalar({ t }, limitePx = 48f)
        assertEquals(GestoFalar.Acao.ACORDAR, g.descer())
        t = 399
        assertEquals(GestoFalar.Acao.SOLTAR_COM_DICA, g.subir())

        g.descer()
        t += 400
        assertEquals(GestoFalar.Acao.SOLTAR, g.subir())
        assertEquals(GestoFalar.Acao.NADA, g.interromper())

        g.descer()
        assertEquals(GestoFalar.Acao.NADA, g.mover(48f))
        assertEquals(GestoFalar.Acao.CANCELAR, g.mover(48.5f))
        assertEquals(GestoFalar.Acao.NADA, g.mover(100f))
        assertEquals(GestoFalar.Acao.NADA, g.subir())

        g.descer()
        assertEquals(GestoFalar.Acao.CANCELAR, g.interromper())
    }

    @Test
    fun `distancia para fora do botao`() {
        assertEquals(0f, foraDoBotao(10f, 10f, 88f, 88f))
        assertEquals(12f, foraDoBotao(100f, 10f, 88f, 88f))
        assertEquals(50f, foraDoBotao(10f, -50f, 88f, 88f))
    }

    @Test
    fun `onda segue o nivel, decai em 120 ms e para`() {
        val o = OndaVoz()
        assertTrue(o.parada)
        o.avancar(1f, 0)
        o.avancar(1f, 40)
        assertEquals(1f, o.alturas[0], 0.001f)
        assertFalse(o.parada)
        o.avancar(0f, 160)
        assertEquals(0.368f, o.alturas[0], 0.01f) // e^-1 depois de 120 ms
        o.avancar(0f, 5_000)
        assertTrue(o.alturas.all { it == 0f })
        assertTrue(o.parada)
        assertEquals(OndaVoz.BARRAS, o.alturas.size)
        assertNotNull(o.alturas)
    }
}
