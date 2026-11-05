package br.com.dekasis.condessa.ui.telaa

import br.com.dekasis.condessa.estado.EstadoCondessa
import br.com.dekasis.condessa.estado.Evento
import br.com.dekasis.condessa.estado.MaquinaCondessa
import br.com.dekasis.condessa.estado.Modo
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.voz.android.RotaAudio
import br.com.dekasis.condessa.voz.logica.Gatilho
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancelChildren
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M7 (parte fila) e a ligação da tela com a máquina real; `Orquestrador` e rota falsos. */
@OptIn(ExperimentalCoroutinesApi::class)
class ControleTelaATest {
    private var agora = 0L

    private inner class Turnos(val maquina: MaquinaCondessa) : PortaTurnos {
        val log = ArrayList<String>()
        val textos = ArrayList<String>()
        override fun iniciar() { log += "iniciar" }
        override fun aoVisivel() { log += "visivel" }
        override fun aoFundo() { log += "fundo" }
        override fun acordar(gatilho: Gatilho) {
            log += "acordar:$gatilho"
            maquina.tratar(Evento.Acordar(gatilho))
        }
        override fun soltar() { log += "soltar" }
        override fun cancelar() { log += "cancelar" }
        override fun enviarTexto(texto: String): Boolean {
            val c = maquina.estado.value.condessa
            if (c != EstadoCondessa.DORMINDO && c != EstadoCondessa.FALANDO) return false
            textos += texto
            maquina.tratar(Evento.Acordar(Gatilho.TEXTO))
            maquina.tratar(Evento.Soltar)
            return true
        }
    }

    private class Rota : PortaRota {
        var ligados = 0
        var soltos = 0
        var espera: CompletableDeferred<Unit>? = null
        var saida = RotaAudio.Saida.BLUETOOTH
        override suspend fun ligar(): RotaAudio.Saida {
            ligados++
            espera?.await()
            return saida
        }
        override fun soltar() { soltos++ }
    }

    private inner class Mundo(escopo: TestScope) {
        val maquina = MaquinaCondessa { agora }
        val turnos = Turnos(maquina)
        val rota = Rota()
        val conexao = MutableStateFlow(Conexao.OK)
        val bloqueio = MutableStateFlow(false)
        val falando = ArrayList<Boolean>()
        val escuta = ArrayList<Boolean>()
        var querEscuta = true
        var verificacoes = 0
        var aberturas = 0
        var pareado = true
        var redes = 0
        val c = ControleTelaA(
            maquina, turnos, rota, FilaTexto({ agora }), conexao, bloqueio, escopo.backgroundScope, { agora },
            marcarFalando = { falando += it },
            ligarEscuta = { escuta += it },
            querEscuta = { querEscuta },
            verificar = { verificacoes++ },
            aoAbrir = { aberturas++ },
            pareado = { pareado },
            vigiarRede = {
                redes++
                { redes-- }
            },
            dormir = { CompletableDeferred<Unit>().await() },
        ).also { it.iniciar() }

        /** Encerra o turno de texto em curso. */
        fun fechar() {
            maquina.tratar(Evento.Aceito("t", Modo.NUVEM))
            maquina.tratar(Evento.Fim("t", true, false, null))
        }
    }

    private fun teste(corpo: suspend TestScope.(Mundo) -> Unit) = runTest(UnconfinedTestDispatcher()) {
        corpo(Mundo(this))
        coroutineContext.cancelChildren()
    }

    @Test
    fun `CA-M7 fila recusa o 6o, descarta o de 11 min e preserva a ordem`() {
        val f = FilaTexto({ agora })
        (1..5).forEach { assertTrue(f.adicionar("t$it")) }
        assertFalse(f.adicionar("t6"))
        assertEquals(listOf("t1", "t2", "t3", "t4", "t5"), f.pendentes())
        agora = 11 * 60_000L
        assertEquals(emptyList<String>(), f.pendentes())
        assertTrue(f.adicionar("novo"))
        agora += 60_000L
        assertTrue(f.adicionar("depois"))
        assertEquals("novo", f.primeiro())
        f.removerPrimeiro()
        assertEquals("depois", f.primeiro())
    }

    @Test
    fun `fila vale ate 10 min exatos`() {
        val f = FilaTexto({ agora })
        f.adicionar("x")
        agora = FilaTexto.VALIDADE_MS
        assertEquals("x", f.primeiro())
        agora += 1
        assertNull(f.primeiro())
    }

    @Test
    fun `conexao e bloqueio chegam a maquina`() = teste { m ->
        m.conexao.value = Conexao.SEM_REDE
        assertEquals("Sem internet.", m.maquina.estado.value.faixa?.texto)
        m.bloqueio.value = true
        assertEquals("Atualize para continuar.", m.maquina.estado.value.faixa?.texto)
        assertTrue(m.maquina.estado.value.bloqueioUpdate)
    }

    @Test
    fun `sem conexao o texto vai a fila e sai em ordem quando volta, um por turno`() = teste { m ->
        m.conexao.value = Conexao.SEM_TAILSCALE
        assertEquals(ControleTelaA.ResultadoTexto.NA_FILA, m.c.enviarTexto("um"))
        assertEquals(ControleTelaA.ResultadoTexto.NA_FILA, m.c.enviarTexto("dois"))
        assertEquals(listOf("um", "dois"), m.c.naFila.value)
        assertTrue(m.turnos.textos.isEmpty())

        m.conexao.value = Conexao.OK
        assertEquals(listOf("um"), m.turnos.textos)
        assertEquals(listOf("dois"), m.c.naFila.value)

        m.fechar()
        assertEquals(listOf("um", "dois"), m.turnos.textos)
        assertEquals(emptyList<String>(), m.c.naFila.value)
    }

    @Test
    fun `texto com ela ocupada espera e nao passa na frente da fila`() = teste { m ->
        assertEquals(ControleTelaA.ResultadoTexto.ENVIADO, m.c.enviarTexto("um"))
        assertEquals(ControleTelaA.ResultadoTexto.NA_FILA, m.c.enviarTexto("dois"))
        assertEquals(ControleTelaA.ResultadoTexto.NA_FILA, m.c.enviarTexto("tres"))
        m.fechar()
        assertEquals(listOf("um", "dois"), m.turnos.textos)
        m.fechar()
        assertEquals(listOf("um", "dois", "tres"), m.turnos.textos)
    }

    @Test
    fun `fila cheia devolve a frase`() = teste { m ->
        m.conexao.value = Conexao.SEM_REDE
        repeat(5) { assertEquals(ControleTelaA.ResultadoTexto.NA_FILA, m.c.enviarTexto("t$it")) }
        assertEquals(ControleTelaA.ResultadoTexto.FILA_CHEIA, m.c.enviarTexto("t6"))
        assertEquals(FRASE_FILA_CHEIA, m.c.dica.value)
    }

    @Test
    fun `segurar sem conexao nao abre turno e diz o motivo`() = teste { m ->
        m.conexao.value = Conexao.AYANAMI_FORA
        m.c.acordar(Gatilho.SEGURAR)
        assertEquals("A Ayanami não respondeu.", m.c.dica.value)
        assertEquals(0, m.rota.ligados)
        assertFalse(m.turnos.log.any { it.startsWith("acordar") })
    }

    @Test
    fun `bloqueado a maquina recusa e mostra a faixa, sem subir a rota`() = teste { m ->
        m.bloqueio.value = true
        m.c.acordar(Gatilho.BOTAO_BT)
        assertEquals(EstadoCondessa.DORMINDO, m.maquina.estado.value.condessa)
        assertEquals(0, m.rota.ligados)
    }

    @Test
    fun `rota sobe antes do turno e solta quando ela volta a dormir`() = teste { m ->
        m.c.acordar(Gatilho.SEGURAR)
        assertEquals(1, m.rota.ligados)
        assertEquals(RotaAudio.Saida.BLUETOOTH, m.c.saidaAtual)
        assertEquals(listOf("iniciar", "acordar:SEGURAR"), m.turnos.log)
        assertEquals(EstadoCondessa.OUVINDO, m.maquina.estado.value.condessa)
        m.c.soltar()
        assertEquals("soltar", m.turnos.log.last())
        m.maquina.tratar(Evento.Soltar)
        assertEquals(0, m.rota.soltos)
        m.maquina.tratar(Evento.Erro("x"))
        assertEquals(1, m.rota.soltos)
        assertEquals(RotaAudio.Saida.ALTO_FALANTE, m.c.saidaAtual)
    }

    @Test
    fun `soltar enquanto o SCO sobe desiste e nao grava`() = teste { m ->
        val espera = CompletableDeferred<Unit>()
        m.rota.espera = espera
        m.c.acordar(Gatilho.SEGURAR)
        m.c.acordar(Gatilho.SEGURAR) // segundo toque enquanto sobe: ignorado
        assertEquals(1, m.rota.ligados)
        m.c.soltar()
        espera.complete(Unit)
        assertFalse(m.turnos.log.any { it.startsWith("acordar") || it == "soltar" })
        assertEquals(1, m.rota.soltos)
    }

    @Test
    fun `wake word acorda sozinha e a rota sobe com o turno aberto`() = teste { m ->
        m.maquina.tratar(Evento.Acordar(Gatilho.WAKE))
        assertEquals(1, m.rota.ligados)
    }

    @Test
    fun `wake que acaba enquanto o SCO sobe nao deixa a rota presa`() = teste { m ->
        val espera = CompletableDeferred<Unit>()
        m.rota.espera = espera
        m.maquina.tratar(Evento.Acordar(Gatilho.WAKE))
        m.maquina.tratar(Evento.Cancelar)
        espera.complete(Unit)
        assertEquals(1, m.rota.soltos)
    }

    @Test
    fun `turno de texto nao sobe a rota`() = teste { m ->
        m.c.enviarTexto("oi")
        assertEquals(0, m.rota.ligados)
        m.fechar()
        m.conexao.value = Conexao.SEM_REDE
        m.c.enviarTexto("da fila")
        m.conexao.value = Conexao.OK
        assertEquals(listOf("oi", "da fila"), m.turnos.textos)
        assertEquals(0, m.rota.ligados)
    }

    @Test
    fun `soltar e cancelar so valem com ela ouvindo`() = teste { m ->
        m.c.soltar()
        m.c.cancelar()
        assertEquals(listOf("iniciar"), m.turnos.log)
    }

    @Test
    fun `sessao de midia espelha FALANDO`() = teste { m ->
        m.maquina.tratar(Evento.Acordar(Gatilho.SEGURAR))
        m.maquina.tratar(Evento.Soltar)
        m.maquina.tratar(Evento.Aceito("t", Modo.PC))
        m.maquina.tratar(Evento.AudioComecou)
        assertTrue(m.falando.last())
        m.maquina.tratar(Evento.Erro("x"))
        assertFalse(m.falando.last())
    }

    @Test
    fun `escuta so com tela visivel, preferencia e conexao`() = teste { m ->
        assertEquals(emptyList<Boolean>(), m.escuta.filter { it })
        m.c.aoVisivel()
        assertEquals(true, m.escuta.last())
        m.conexao.value = Conexao.SEM_REDE
        assertEquals(false, m.escuta.last())
        m.conexao.value = Conexao.OK
        assertEquals(true, m.escuta.last())
        m.c.aoFundo()
        assertEquals(false, m.escuta.last())
        m.querEscuta = false
        m.c.aoVisivel()
        assertEquals(false, m.escuta.last())
    }

    @Test
    fun `visivel verifica o saude uma vez por entrada e nao duplica o laco`() = teste { m ->
        m.c.aoVisivel()
        m.c.aoVisivel()
        assertEquals(1, m.verificacoes)
        assertEquals(1, m.aberturas)
        assertEquals(2, m.turnos.log.count { it == "visivel" })
        m.c.aoFundo()
        m.c.aoVisivel()
        assertEquals(2, m.verificacoes)
    }

    @Test
    fun `monitor de rede so com a tela visivel`() = teste { m ->
        m.c.aoVisivel()
        m.c.aoVisivel()
        assertEquals(1, m.redes)
        m.c.aoFundo()
        assertEquals(0, m.redes)
    }

    @Test
    fun `sem parear nao chama a rede`() = teste { m ->
        m.pareado = false
        m.c.aoVisivel()
        assertEquals(0, m.verificacoes)
        assertFalse(m.turnos.log.contains("visivel"))
    }

    @Test
    fun `tentar de novo verifica de novo`() = teste { m ->
        m.c.tentarDeNovo()
        assertEquals(1, m.verificacoes)
    }

    @Test
    fun `hora em que dormiu vale para o idle do retrato`() = teste { m ->
        m.maquina.tratar(Evento.Acordar(Gatilho.SEGURAR))
        agora = 5_000
        m.maquina.tratar(Evento.Cancelar)
        assertEquals(5_000L, m.c.dormiuEmMs.value)
    }
}
