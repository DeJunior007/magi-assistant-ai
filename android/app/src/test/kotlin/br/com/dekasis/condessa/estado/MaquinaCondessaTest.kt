package br.com.dekasis.condessa.estado

import br.com.dekasis.condessa.estado.EstadoCondessa.DORMINDO
import br.com.dekasis.condessa.estado.EstadoCondessa.FALANDO
import br.com.dekasis.condessa.estado.EstadoCondessa.OUVINDO
import br.com.dekasis.condessa.estado.EstadoCondessa.PENSANDO
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.voz.logica.Gatilho
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** CA-M3: tabela das regras da spec §2. */
class MaquinaCondessaTest {
    private var agora = 1_000L
    private var m = MaquinaCondessa { agora }

    private val acordar = Evento.Acordar(Gatilho.SEGURAR)
    private val aceito = Evento.Aceito("T1", Modo.PC)
    private fun fim(audio: Boolean, ok: Boolean = true, turno: String = "T1", erro: String? = null) = Evento.Fim(turno, ok, audio, erro)

    private val pensando = listOf(acordar, Evento.Soltar)
    private val comTurno = pensando + aceito
    private val falando = comTurno + Evento.AudioComecou

    private class Caso(
        val nome: String,
        val antes: List<Evento>,
        val evento: Evento,
        val esperado: EstadoCondessa,
        val turno: String? = "?",
        val legenda: String? = null,
    )

    private val tabela = listOf(
        Caso("01 acordar em DORMINDO", emptyList(), acordar, OUVINDO, null),
        Caso("02 barge-in em FALANDO", falando, Evento.Acordar(Gatilho.WAKE), OUVINDO, null, ""),
        Caso("03 acordar em PENSANDO ignora", comTurno, Evento.Acordar(Gatilho.WAKE), PENSANDO, "T1"),
        Caso("04 acordar em OUVINDO ignora", listOf(acordar), Evento.Acordar(Gatilho.WAKE), OUVINDO, null),
        Caso("05 soltar em OUVINDO", listOf(acordar), Evento.Soltar, PENSANDO, null),
        Caso("06 soltar em DORMINDO ignora", emptyList(), Evento.Soltar, DORMINDO, null),
        Caso("07 cancelar em OUVINDO", listOf(acordar), Evento.Cancelar, DORMINDO, null),
        Caso("08 cancelar em PENSANDO ignora", comTurno, Evento.Cancelar, PENSANDO, "T1"),
        Caso("09 aceito guarda o turno", pensando, aceito, PENSANDO, "T1"),
        Caso("10 aceito fora de PENSANDO ignora", emptyList(), aceito, DORMINDO, null),
        Caso("11 texto em PENSANDO mostra e fica", comTurno, Evento.Texto("T1", "Oi."), PENSANDO, "T1", "Oi."),
        Caso("12 áudio começou depois do texto", comTurno + Evento.Texto("T1", "Oi."), Evento.AudioComecou, FALANDO, "T1", "Oi."),
        Caso("13 áudio começou sem turno ignora", emptyList(), Evento.AudioComecou, DORMINDO, null),
        Caso("14 fim sem áudio dorme com legenda", comTurno + Evento.Texto("T1", "Oi."), fim(false), DORMINDO, null, "Oi."),
        Caso("15 fim com áudio espera", comTurno, fim(true), PENSANDO, "T1"),
        Caso("16 áudio acabou com fim visto segura 1,5 s", falando + fim(true), Evento.AudioAcabou, FALANDO, "T1"),
        Caso("17 410: acabou sem começar só legenda", comTurno + Evento.Texto("T1", "Oi.") + fim(true), Evento.AudioAcabou, DORMINDO, null, "Oi."),
        Caso("18 410 antes do fim", comTurno + Evento.AudioAcabou, fim(true), DORMINDO, null),
        Caso("19 turno alheio: texto", comTurno, Evento.Texto("T2", "alheio"), PENSANDO, "T1", ""),
        Caso("20 turno alheio: fim", comTurno, fim(false, turno = "T2"), PENSANDO, "T1"),
        Caso("21 turno atrasado depois de dormir", comTurno + fim(false), Evento.Texto("T1", "tarde"), DORMINDO, null, ""),
        Caso("22 erro em qualquer estado", falando, Evento.Erro("Sem conexão."), DORMINDO, null, "Sem conexão."),
        Caso("23 fim falho sem texto não vaza código", comTurno, fim(false, ok = false, erro = "pc_caiu"), DORMINDO, null, MaquinaCondessa.NAO_RESPONDEU),
    )

    @Test
    fun tabelaDeTransicoes() {
        assert(tabela.size >= 20)
        for (c in tabela) {
            m = MaquinaCondessa { agora }
            c.antes.forEach(m::tratar)
            m.tratar(c.evento)
            val s = m.estado.value
            assertEquals(c.nome, c.esperado, s.condessa)
            if (c.turno != "?") assertEquals(c.nome, c.turno, s.turno)
            if (c.legenda != null) assertEquals(c.nome, c.legenda, s.legenda)
        }
    }

    @Test
    fun fimFalhoComTextoGuardaAFraseDoServidor() {
        comTurno.forEach(m::tratar)
        m.tratar(Evento.Texto("T1", "Deu ruim aqui."))
        m.tratar(fim(false, ok = false, erro = "tempo"))
        assertEquals("Deu ruim aqui.", m.estado.value.legenda)
    }

    @Test
    fun acordarNovoLimpaOTurnoAnterior() {
        (comTurno + Evento.Ouvido("T1", "oi") + Evento.Texto("T1", "Oi.") + fim(false)).forEach(m::tratar)
        assertEquals("oi", m.estado.value.falaPedro)
        m.tratar(acordar)
        assertEquals("", m.estado.value.falaPedro)
        assertEquals("", m.estado.value.legenda)
    }

    @Test
    fun dormeUmEMeioSegundoDepoisDoAudio() {
        (falando + fim(true)).forEach(m::tratar)
        agora += 10_000
        m.tratar(Evento.AudioAcabou)
        m.tratar(Evento.Tique(agora + 1_499))
        assertEquals(FALANDO, m.estado.value.condessa)
        m.tratar(Evento.Tique(agora + 1_500))
        assertEquals(DORMINDO, m.estado.value.condessa)
        assertNull(m.estado.value.turno)
    }

    @Test
    fun audioQueAcabaAntesDoFimEsperaOFimESoEntaoConta() {
        (falando + Evento.AudioAcabou).forEach(m::tratar)
        m.tratar(Evento.Tique(agora + 5_000))
        assertEquals(FALANDO, m.estado.value.condessa)
        agora += 5_000
        m.tratar(fim(true))
        m.tratar(Evento.Tique(agora + 1_500))
        assertEquals(DORMINDO, m.estado.value.condessa)
    }

    @Test
    fun cinquentaSegundosSemFim() {
        comTurno.forEach(m::tratar)
        m.tratar(Evento.Tique(agora + 49_999))
        assertEquals(PENSANDO, m.estado.value.condessa)
        m.tratar(Evento.Tique(agora + 50_000))
        assertEquals(DORMINDO, m.estado.value.condessa)
        assertEquals("Ela não respondeu; tenta de novo?", m.estado.value.legenda)
    }

    @Test
    fun cinquentaSegundosComFimMasSemAudioGuardaALegenda() {
        (comTurno + Evento.Texto("T1", "Oi.") + fim(true)).forEach(m::tratar)
        m.tratar(Evento.Tique(agora + 50_000))
        assertEquals(DORMINDO, m.estado.value.condessa)
        assertEquals("Oi.", m.estado.value.legenda)
    }

    @Test
    fun falaLongaComFimVistoNaoCorta() {
        (falando + fim(true)).forEach(m::tratar)
        m.tratar(Evento.Tique(agora + 120_000))
        assertEquals(FALANDO, m.estado.value.condessa)
    }

    @Test
    fun bloqueioRecusaAcordarComFaixa() {
        m.tratar(Evento.Bloqueio(true))
        m.tratar(acordar)
        val s = m.estado.value
        assertEquals(DORMINDO, s.condessa)
        assertEquals("Atualize para continuar.", s.faixa?.texto)
        assertEquals(true, s.bloqueioUpdate)
        m.tratar(Evento.Bloqueio(false))
        assertNull(m.estado.value.faixa)
        m.tratar(acordar)
        assertEquals(OUVINDO, m.estado.value.condessa)
    }

    @Test
    fun conexaoViraFaixaEUpdateManda() {
        m.tratar(Evento.MudouConexao(Conexao.SEM_TAILSCALE))
        assertEquals("Abrir Tailscale", m.estado.value.faixa?.acao)
        m.tratar(Evento.Bloqueio(true))
        assertEquals("Atualize para continuar.", m.estado.value.faixa?.texto)
        m.tratar(Evento.Bloqueio(false))
        m.tratar(Evento.MudouConexao(Conexao.CASA_FORA))
        assertNull("CASA_FORA só aparece na TV", m.estado.value.faixa)
        m.tratar(Evento.MudouConexao(Conexao.OK))
        assertNull(m.estado.value.faixa)
    }
}
