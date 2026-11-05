package br.com.dekasis.condessa.voz.android

import android.view.KeyEvent
import br.com.dekasis.condessa.voz.logica.Gatilho
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M19 (núcleo JVM): botão do fone. O microfone só nos 3 casos está no `PipelineVozRealTest`. */
class SessaoMidiaTest {
    private class PortaFalsa : PortaBotao {
        val chamadas = mutableListOf<String>()
        override fun acordar(gatilho: Gatilho) { chamadas += "acordar:$gatilho" }
        override fun pararFala() { chamadas += "pararFala" }
    }

    private var agora = 0L
    private val porta = PortaFalsa()
    private val controle = ControleSessao { agora }.also { it.porta = porta }

    private fun ControleSessao.descida(tecla: Int, repeticao: Int = 0) =
        tratarBotao(tecla, KeyEvent.ACTION_DOWN, repeticao)

    @Test
    fun `gancho e play-pause curtos dormindo acordam com BOTAO_BT`() {
        assertTrue(controle.descida(KeyEvent.KEYCODE_HEADSETHOOK))
        assertTrue(controle.descida(KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE))
        assertEquals(listOf("acordar:BOTAO_BT", "acordar:BOTAO_BT"), porta.chamadas)
    }

    @Test
    fun `falando o botao so para a fala`() {
        controle.marcarFalando(true)
        controle.descida(KeyEvent.KEYCODE_HEADSETHOOK)
        controle.descida(KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE)
        assertEquals(listOf("pararFala", "pararFala"), porta.chamadas)
    }

    @Test
    fun `depois da fala o botao volta a acordar`() {
        controle.marcarFalando(true)
        controle.marcarFalando(false)
        controle.descida(KeyEvent.KEYCODE_HEADSETHOOK)
        assertEquals(listOf("acordar:BOTAO_BT"), porta.chamadas)
    }

    @Test
    fun `soltar o botao nao conta outra vez`() {
        controle.marcarFalando(true)
        controle.descida(KeyEvent.KEYCODE_HEADSETHOOK)
        controle.marcarFalando(false)
        assertTrue(controle.tratarBotao(KeyEvent.KEYCODE_HEADSETHOOK, KeyEvent.ACTION_UP, 0))
        assertEquals(listOf("pararFala"), porta.chamadas)
    }

    @Test
    fun `outros botoes sao consumidos sem efeito`() {
        val outros = listOf(
            KeyEvent.KEYCODE_MEDIA_NEXT,
            KeyEvent.KEYCODE_MEDIA_PREVIOUS,
            KeyEvent.KEYCODE_MEDIA_PLAY,
            KeyEvent.KEYCODE_MEDIA_PAUSE,
            KeyEvent.KEYCODE_MEDIA_STOP,
            KeyEvent.KEYCODE_VOLUME_UP,
        )
        for (tecla in outros) assertTrue(controle.descida(tecla))
        assertEquals(emptyList<String>(), porta.chamadas)
    }

    @Test
    fun `botao segurado nao repete`() {
        assertTrue(controle.descida(KeyEvent.KEYCODE_HEADSETHOOK, repeticao = 1))
        assertEquals(emptyList<String>(), porta.chamadas)
    }

    @Test
    fun `sem porta ligada o botao nao quebra`() {
        val solto = ControleSessao { agora }
        assertTrue(solto.descida(KeyEvent.KEYCODE_HEADSETHOOK))
    }

    @Test
    fun `app aberto nunca expira e fechado sem fala encerra na hora`() {
        controle.appAberto(true)
        agora = 3 * ControleSessao.PRAZO_MS
        assertEquals(ControleSessao.SEM_PRAZO, controle.restanteMs())
        controle.appAberto(false)
        assertEquals(0L, controle.restanteMs())
    }

    @Test
    fun `dez minutos contam do fim da ultima fala mesmo com o app fechado antes`() {
        controle.appAberto(true)
        agora = 1_000
        controle.marcarFalando(true)
        controle.appAberto(false)
        agora = 5 * ControleSessao.PRAZO_MS
        assertEquals("falando não expira", ControleSessao.SEM_PRAZO, controle.restanteMs())
        controle.marcarFalando(false)
        val fim = agora
        assertEquals(ControleSessao.PRAZO_MS, controle.restanteMs())
        agora = fim + ControleSessao.PRAZO_MS - 1
        assertEquals(1L, controle.restanteMs())
        agora = fim + ControleSessao.PRAZO_MS
        assertEquals(0L, controle.restanteMs())
    }

    @Test
    fun `reabrir depois do prazo volta a segurar a sessao`() {
        controle.marcarFalando(true)
        controle.marcarFalando(false)
        agora = 2 * ControleSessao.PRAZO_MS
        assertEquals(0L, controle.restanteMs())
        controle.appAberto(true)
        assertEquals(ControleSessao.SEM_PRAZO, controle.restanteMs())
    }

    @Test
    fun `mudanca de estado avisa o servico`() {
        var avisos = 0
        controle.aoMudar = { avisos++ }
        controle.appAberto(true)
        controle.marcarFalando(true)
        controle.appAberto(false)
        assertEquals(3, avisos)
    }
}
