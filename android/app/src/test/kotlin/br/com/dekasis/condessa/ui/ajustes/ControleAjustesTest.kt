package br.com.dekasis.condessa.ui.ajustes

import br.com.dekasis.condessa.estado.AnelMedicoes
import br.com.dekasis.condessa.estado.Marco
import br.com.dekasis.condessa.rede.android.EstadoUpdate
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.Preferencias
import br.com.dekasis.condessa.rede.logica.VersaoApp
import br.com.dekasis.condessa.retrato.logica.ResultadoRetrato
import br.com.dekasis.condessa.ui.diagnostico.LinhaDiagnostico
import br.com.dekasis.condessa.ui.diagnostico.ModeloDiagnostico
import br.com.dekasis.condessa.update.EstadoPermissao
import br.com.dekasis.condessa.update.PermissaoInstalar
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** R5.5 (tabela §8.2 e sincronização), 7 toques, linha de versão e Diagnóstico, em JVM puro. */
class ControleAjustesTest {
    private class LojaFalsa(var p: PrefsAjustes = PrefsAjustes()) : LojaPrefs {
        var gravacoes = 0
        override suspend fun ler() = p
        override suspend fun gravar(p: PrefsAjustes) {
            this.p = p
            gravacoes++
        }
    }

    private val loja = LojaFalsa()
    private val enviados = mutableListOf<Preferencias>()
    private var falhar: Exception? = null
    private var saiuDaAyanami = 0
    private var foiParear = 0

    private val c = ControleAjustes(
        loja = loja,
        sincronizar = { p -> falhar?.let { throw it }; enviados += p },
        sairDaAyanami = { saiuDaAyanami++; throw ErroAyanami.SemConexao(Conexao.AYANAMI_FORA) },
        aoSair = { foiParear++ },
    )

    @Test fun `padrões e chaves da tabela 8_2`() {
        val p = PrefsAjustes()
        assertEquals(listOf("celular-pedro", true, true, "23:00-07:30", null, false, true, false, "auto"),
            listOf(p.nome, p.push, p.pushComPc, p.silencio, p.tvPadrao, p.vozEmTexto, p.escutaAppAberto, p.escutaSegundoPlano, p.saidaAudio))
        assertEquals(
            setOf("push", "push_com_pc", "silencio", "tv_padrao", "voz_em_texto"),
            Chave.entries.filter { it.sincroniza }.map { it.nome }.toSet(),
        )
        assertEquals(Preferencias(true, true, "23:00-07:30", null, false), p.paraAyanami())
    }

    @Test fun `chave que sincroniza grava local e manda o conjunto`() = runBlocking {
        c.carregar()
        c.push(false)
        c.tvPadrao("Sala")
        c.vozEmTexto(true)
        assertEquals(3, loja.gravacoes)
        assertEquals(Preferencias(false, true, "23:00-07:30", "Sala", true), enviados.last())
        assertEquals(3, enviados.size)
    }

    @Test fun `chave local não vai à Ayanami`() = runBlocking {
        c.carregar()
        c.escutaAppAberto(false)
        c.saidaAudio(PrefsAjustes.SAIDA_ALTO_FALANTE)
        c.escutaSegundoPlano(true)
        assertEquals(PrefsAjustes(escutaAppAberto = false, saidaAudio = "alto_falante", escutaSegundoPlano = true), loja.p)
        assertTrue(enviados.isEmpty())
    }

    @Test fun `falha de rede mantém o local, avisa e reenvia depois`() = runBlocking {
        c.carregar()
        falhar = ErroAyanami.SemConexao(Conexao.AYANAMI_FORA)
        c.pushComPc(false)
        assertFalse(loja.p.pushComPc)
        assertTrue(c.pendente)
        assertTrue(c.estado.value.aviso!!.startsWith("Gravado no aparelho"))
        falhar = null
        c.saidaAudio(PrefsAjustes.SAIDA_ALTO_FALANTE) // local, mas leva o pendente junto
        assertFalse(c.pendente)
        assertEquals(false, enviados.single().pushComPc)
    }

    @Test fun `silêncio fora do formato não grava`() = runBlocking {
        c.carregar()
        c.silencio("23h-7h")
        assertEquals("Silêncio no formato 23:00-07:30.", c.estado.value.aviso)
        assertEquals(0, loja.gravacoes)
        c.silencio("22:30-06:00")
        assertEquals("22:30-06:00", loja.p.silencio)
        c.silencio("")
        assertEquals("", enviados.last().silencio)
        assertFalse(ControleAjustes.silencioValido("24:00-07:00"))
    }

    @Test fun `sair chama o DELETE e vai a Parear mesmo com a Ayanami fora`() = runBlocking {
        c.sair()
        assertEquals(1, saiuDaAyanami)
        assertEquals(1, foiParear)
        assertFalse(c.estado.value.saindo)
    }

    @Test fun `7 toques seguidos abrem o Diagnóstico, pausa recomeça`() {
        var t = 0L
        val k = ContadorToques({ t })
        repeat(5) { assertFalse(k.tocar()); t += 300 }
        t += 2_000 // pausa
        val r = (1..7).map { k.tocar().also { t += 300 } }
        assertEquals(List(6) { false } + true, r)
        assertFalse(k.tocar()) // zerou
    }

    @Test fun `linha de versão e arte`() {
        val v = VersaoApp(7, "1.2.0", "aa", 1, 1, "", "", "bb")
        assertNull(ControleAjustes.textoUpdate(EstadoUpdate.Nada, EstadoPermissao.PEDIR))
        assertEquals(PermissaoInstalar.FAIXA_AJUSTES, ControleAjustes.textoUpdate(EstadoUpdate.Disponivel(v), EstadoPermissao.RECUSADA))
        assertTrue(ControleAjustes.textoUpdate(EstadoUpdate.Obrigatoria(v), EstadoPermissao.PODE)!!.contains("1.2.0"))
        ResultadoRetrato.entries.forEach { assertNotNull(ControleAjustes.fraseArte(it)) }
    }

    @Test fun `diagnóstico - p50 e p90 por marco desde t_soltar`() {
        val anel = AnelMedicoes()
        listOf(100L, 200L, 300L).forEachIndexed { i, d ->
            anel.registrar("t$i", Marco.SOLTAR, 1_000)
            anel.registrar("t$i", Marco.ACEITO, 1_000 + d)
        }
        val tab = ModeloDiagnostico.tabela(anel)
        assertEquals(listOf("t_202", "t_turno_texto", "t_1o_audio"), tab.map { it.marco })
        assertEquals(LinhaDiagnostico("t_202", 200, 300, 3), tab[0])
        assertEquals(0, tab[2].n)
        assertEquals("t_202  p50 200 ms · p90 300 ms · n=3", tab[0].texto())
        assertEquals("t2 t_202 1300", ModeloDiagnostico.recentes(anel).first())
    }
}
