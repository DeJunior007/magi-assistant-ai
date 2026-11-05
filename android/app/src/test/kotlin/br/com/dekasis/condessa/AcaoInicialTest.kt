package br.com.dekasis.condessa

import android.content.Intent
import br.com.dekasis.condessa.push.Canal
import br.com.dekasis.condessa.voz.android.SessaoMidia
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.w3c.dom.Element

/** CA-M19: `VOICE_COMMAND` abre a `MainActivity` com a flag de ouvir (decisão + manifesto mesclado). */
class AcaoInicialTest {
    private val ns = "http://schemas.android.com/apk/res/android"

    private fun manifesto(): Element {
        val caminho = System.getProperty("condessa.manifesto") ?: error("sem condessa.manifesto")
        val f = DocumentBuilderFactory.newInstance().apply { isNamespaceAware = true }
        return f.newDocumentBuilder().parse(File(caminho)).documentElement
    }

    private fun Element.filhos(nome: String) = getElementsByTagName(nome).let { l ->
        (0 until l.length).map { l.item(it) as Element }
    }

    @Test
    fun `VOICE_COMMAND pede para ouvir`() {
        assertEquals(AcaoInicial.OUVIR, AcaoInicial.de(Intent.ACTION_VOICE_COMMAND, daLista = false))
    }

    @Test
    fun `abrir pelo icone nao liga o microfone`() {
        assertEquals(AcaoInicial.NENHUMA, AcaoInicial.de(Intent.ACTION_MAIN, daLista = false))
        assertEquals(AcaoInicial.NENHUMA, AcaoInicial.de(null, daLista = false))
    }

    @Test
    fun `reabrir pela lista de recentes nao repete o VOICE_COMMAND`() {
        assertEquals(AcaoInicial.NENHUMA, AcaoInicial.de(Intent.ACTION_VOICE_COMMAND, daLista = true))
    }

    @Test
    fun `manifesto entrega VOICE_COMMAND a MainActivity`() {
        val atividade = manifesto().filhos("activity").single { it.getAttributeNS(ns, "name").endsWith(".MainActivity") }
        val acoes = atividade.filhos("action").map { it.getAttributeNS(ns, "name") }
        assertTrue(Intent.ACTION_VOICE_COMMAND in acoes)
    }

    @Test
    fun `manifesto declara a SessaoMidia como FGS mediaPlayback`() {
        val servico = manifesto().filhos("service").single { it.getAttributeNS(ns, "name") == SessaoMidia::class.java.name }
        assertEquals("mediaPlayback", servico.getAttributeNS(ns, "foregroundServiceType"))
    }

    @Test
    fun `canal da sessao e o mesmo dos Canais`() {
        assertEquals(Canal.MIDIA.id, SessaoMidia.CANAL)
    }
}
