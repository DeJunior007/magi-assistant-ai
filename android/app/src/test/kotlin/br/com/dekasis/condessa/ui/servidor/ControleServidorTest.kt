package br.com.dekasis.condessa.ui.servidor

import br.com.dekasis.condessa.rede.logica.FilaSaude
import br.com.dekasis.condessa.rede.logica.JsonAyanami
import br.com.dekasis.condessa.rede.logica.OnlineSaude
import br.com.dekasis.condessa.rede.logica.Saude
import br.com.dekasis.condessa.ui.gaveta.ClienteGavetaFalso
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** R5.4: linhas do vigia (`ayanami/servidor.py`) e do `/saude`. */
class ControleServidorTest {
    private val vigia = JsonAyanami.parseToJsonElement(
        """{"estado":"ok","idade_s":30,"cpu":{"minecraft":{"nucleos":"0-1","uso":41.6},"ayanami":{"nucleos":"2-3","uso":7}},
           "ram":{"total_gib":16,"disponivel_gib":10},"disco":{"total_gib":100,"livre_gib":10},
           "minecraft":{"status":"running","jogadores":2,"max_jogadores":10,"tps":19.94},"alertas":["disco"],"resumo":"Tudo certo."}""",
    ).jsonObject

    @Test fun linhasDoVigiaEDaSaude() {
        val saude = Saude(true, "ok", fila = mapOf("rapida" to FilaSaude(2, 1, 0)), online = OnlineSaude(pc = true, casa = false, celulares = 1))
        val l = ControleServidor.linhas(vigia, saude).associateBy { it.rotulo }
        assertEquals(Nivel.OK, l["Leitura"]?.nivel)
        assertEquals("minecraft 42% · ayanami 7%", l["CPU"]?.valor)
        assertEquals("6.0 GiB de 16.0 GiB em uso", l["RAM"]?.valor)
        assertEquals(Nivel.AVISO, l["Disco"]?.nivel)
        assertEquals("no ar · 2/10 jogadores · TPS 19.9", l["Minecraft"]?.valor)
        assertEquals(Nivel.ERRO, l["Alertas"]?.nivel)
        assertEquals("2 esperando · 1 rodando · 0 falhas em 24 h", l["Fila"]?.valor)
        assertEquals("PC sim · casa não · 1 celular(es)", l["Online"]?.valor)
    }

    @Test fun ausenteEFalhaDeRede() = runTest {
        val c = ClienteGavetaFalso().apply {
            serv = { JsonAyanami.parseToJsonElement("""{"estado":"ausente","resumo":"Sem leitura."}""").jsonObject }
            saudeR = { throw IllegalStateException("x") }
        }
        val k = ControleServidor(c)
        k.carregar()
        val e = k.estado.value
        assertEquals("Sem leitura.", e.resumo)
        assertEquals(listOf(LinhaServidor("Leitura", "ausente", Nivel.ERRO)), e.linhas)
        assertTrue(e.aviso != null)
    }
}
