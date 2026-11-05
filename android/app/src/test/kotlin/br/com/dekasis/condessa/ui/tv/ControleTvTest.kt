package br.com.dekasis.condessa.ui.tv

import br.com.dekasis.condessa.rede.logica.AppInfo
import br.com.dekasis.condessa.rede.logica.CasaEstado
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.EstadoTv
import br.com.dekasis.condessa.rede.logica.TvInfo
import br.com.dekasis.condessa.ui.gaveta.ClienteGavetaFalso
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M8: sem TV, casa fora, botões só das `caps`, desligar só com 2º toque em 3 s; R4.5 e vol ± a 200 ms. */
@OptIn(ExperimentalCoroutinesApi::class)
class ControleTvTest {
    private var agora = 0L
    private val todas = listOf("power_on", "power_off", "vol_step", "mute", "channel", "input", "app", "key", "text")
    private fun tv(id: String = "sala", caps: List<String> = todas, padrao: Boolean = false) =
        TvInfo(id, "TV da $id", "samsung", caps = caps, entradas = listOf("hdmi1", "hdmi2"), apps = listOf("netflix"), padrao = padrao)
    private fun casaDe(vararg tvs: TvInfo, online: Boolean = true, tvOnline: Boolean = true) =
        CasaEstado(online, null, tvs.toList(), tvs.map { EstadoTv(it.id, it.nome, it.driver, online = tvOnline) }, listOf(AppInfo("netflix", "Netflix")))

    private suspend fun controle(c: ClienteGavetaFalso, padrao: String? = null) = ControleTv(c, { agora }).also { it.carregar(padrao) }

    @Test fun semTvMostraOTextoDoR43() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe() } }
        val v = controle(c).vista()
        assertTrue(v.semTv)
        assertEquals("Nenhuma TV pareada — no PC: magi-casa descobrir", ControleTv.SEM_TV)
        assertTrue(v.botoes.isEmpty())
    }

    @Test fun casaOfflineDeixaBotoesDesabilitadosENaoChama() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv(), online = false) } }
        val t = controle(c)
        val v = t.vista()
        assertFalse(v.habilitado)
        assertEquals(ControleTv.CASA_FORA, v.motivo)
        t.tocar(v.botoes.first { it.chave == "power_on" })
        assertEquals(0, c.acoes.size)
    }

    @Test fun tvForaDaRedeTambemDesabilita() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv(), tvOnline = false) } }
        val v = controle(c).vista()
        assertFalse(v.habilitado)
        assertEquals(ControleTv.TV_FORA, v.motivo)
    }

    @Test fun erro503CasaOfflineAoCarregar() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { throw ErroAyanami.Http(503, "casa_offline", "x") } }
        val v = controle(c).vista()
        assertFalse(v.habilitado)
        assertEquals(ControleTv.CASA_FORA, v.motivo)
        assertFalse(v.semTv)
    }

    @Test fun soOsBotoesDasCaps() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv(caps = listOf("power_on", "vol_step"))) } }
        val v = controle(c).vista()
        assertEquals(listOf("power_on", "vol_down", "vol_up"), v.botoes.map { it.chave })
        assertFalse(v.digitar)
        val tudo = botoesDaTv(tv(), listOf(AppInfo("netflix", "Netflix"))).map { it.chave }
        assertTrue(tudo.containsAll(listOf("power_off", "mute", "ch_up", "input:hdmi2", "app:netflix", "key:ok")))
        assertEquals("Netflix", botoesDaTv(tv(), listOf(AppInfo("netflix", "Netflix"))).first { it.chave == "app:netflix" }.rotulo)
    }

    @Test fun desligarSemSegundoToqueEm3sNaoChama() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv()) } }
        val t = controle(c)
        val desligar = t.vista().botoes.first { it.chave == "power_off" }
        t.tocar(desligar)
        assertEquals(0, c.acoes.size)
        assertEquals(ControleTv.TOQUE_DE_NOVO, t.estado.value.aviso)
        agora += 3_001
        t.tocar(desligar) // passou da janela: arma de novo
        assertEquals(0, c.acoes.size)
        agora += 2_000
        t.tocar(desligar)
        assertEquals(1, c.acoes.size)
        val (id, pedido) = c.acoes.single()
        assertEquals("sala", id)
        assertEquals("tv.power_off", pedido.intent)
        assertTrue(pedido.confirmed)
    }

    @Test fun outroBotaoNaoContaComoSegundoToque() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv()) } }
        val t = controle(c)
        val b = t.vista().botoes
        t.tocar(b.first { it.chave == "power_off" })
        t.tocar(b.first { it.chave == "mute" })
        t.tocar(b.first { it.chave == "power_off" })
        assertEquals(listOf("tv.mute"), c.acoes.map { it.second.intent })
    }

    @Test fun tvInicialPelaPreferenciaDepoisPadraoDepoisPrimeira() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv("sala"), tv("quarto", padrao = true)) } }
        assertEquals("quarto", controle(c).vista().tv?.id)
        assertEquals("sala", controle(c, padrao = "TV da sala").vista().tv?.id)
    }

    @Test fun teclaDeVolumeViraVolDaTv() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv()) } }
        val t = controle(c)
        assertTrue(t.tecla(KEYCODE_VOLUME_UP))
        assertTrue(t.tecla(KEYCODE_VOLUME_DOWN))
        assertFalse(t.tecla(66))
        assertEquals(listOf(listOf("volume", "+1")), c.acoes[0].second.slots)
        assertEquals(listOf(listOf("volume", "-1")), c.acoes[1].second.slots)
        val semVol = ClienteGavetaFalso().apply { casa = { casaDe(tv(caps = listOf("power_on"))) } }
        assertFalse(controle(semVol).tecla(KEYCODE_VOLUME_UP)) // não consome: o volume do celular segue
    }

    @Test fun segurarVolRepeteA200ms() = runTest {
        val c = ClienteGavetaFalso().apply { casa = { casaDe(tv()) } }
        val t = controle(c)
        val mais = t.vista().botoes.first { it.chave == VOL_MAIS }
        val job = launch { t.segurar(mais) }
        runCurrent()
        assertEquals(1, c.acoes.size)
        advanceTimeBy(1_001)
        assertEquals(6, c.acoes.size)
        job.cancel()
        advanceTimeBy(1_000)
        assertEquals(6, c.acoes.size)
    }

    @Test fun mudoAlternaPeloEstado() = runTest {
        val c = ClienteGavetaFalso().apply {
            casa = { casaDe(tv()).let { it.copy(estados = it.estados.map { e -> e.copy(mudo = true) }) } }
        }
        val t = controle(c)
        t.tocar(t.vista().botoes.first { it.chave == "mute" })
        assertEquals("tv.unmute", c.acoes.single().second.intent)
        assertNull(c.acoes.single().second.args["step"])
    }
}
