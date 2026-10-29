package br.com.dekasis.condessa.rede

import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.Conectividade
import br.com.dekasis.condessa.rede.android.CofreArquivo
import br.com.dekasis.condessa.rede.android.PoliticaHost
import br.com.dekasis.condessa.rede.android.Sondas
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.Diagnostico
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.teste.AyanamiFalsa
import java.io.File
import java.nio.file.Files
import javax.crypto.KeyGenerator
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class SondasFalsas(var rede: Boolean = true, var vpn: Boolean = true, var dns: Boolean = true) : Sondas {
    val hosts = mutableListOf<String>()
    override fun rede() = rede
    override fun vpn() = vpn
    override suspend fun dns(host: String): Boolean {
        hosts += host
        return dns
    }
}

/** CA-M7 (parte `classificar`) e a sonda de saúde (R9.1–R9.2). */
class ConectividadeTest {
    private class Parar : RuntimeException()

    private lateinit var dir: File
    private lateinit var falsa: AyanamiFalsa
    private lateinit var api: ApiAyanami
    private val sondas = SondasFalsas()
    private val esperas = mutableListOf<Long>()

    @Before fun antes() = runBlocking {
        dir = Files.createTempDirectory("conect").toFile()
        falsa = AyanamiFalsa().iniciar()
        val chave = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
        api = ApiAyanami(CofreArquivo(File(dir, "cofre.bin")) { chave }, politica = PoliticaHost(exigirHttps = false, sufixo = null))
        api.trocarCodigo(falsa.base, AyanamiFalsa.CODIGO, "celular-pedro")
        Unit
    }

    @After fun depois() {
        falsa.close()
        dir.deleteRecursively()
    }

    private fun conect(aoDormir: (Int) -> Unit = {}) = Conectividade(sondas, api, { "ayanami.exemplo.ts.net" }) {
        esperas += it
        aoDormir(esperas.size)
    }

    @Test fun `CA-M7 classificar 6 combinacoes`() {
        val casos = listOf(
            listOf(false, false, false, false) to Conexao.SEM_REDE,
            listOf(false, true, true, true) to Conexao.SEM_REDE,
            listOf(true, false, true, true) to Conexao.SEM_TAILSCALE,
            listOf(true, true, false, true) to Conexao.SEM_TAILSCALE,
            listOf(true, true, true, false) to Conexao.AYANAMI_FORA,
            listOf(true, true, true, true) to Conexao.OK,
        )
        for ((e, esperado) in casos) {
            assertEquals("$e", esperado, Conectividade.classificar(e[0], e[1], e[2], e[3]))
        }
    }

    @Test fun `sem rede ou sem VPN nem chama o saude`() = runBlocking {
        val c = conect()
        sondas.rede = false
        assertEquals(Conexao.SEM_REDE, c.verificar())
        sondas.rede = true
        sondas.vpn = false
        assertEquals(Conexao.SEM_TAILSCALE, c.verificar())
        assertEquals(Conexao.SEM_TAILSCALE, c.estado.value)
        assertEquals(0, falsa.chamadas("GET /saude"))
        assertTrue(sondas.hosts.isEmpty())
    }

    @Test fun `DNS do host falha vira SEM_TAILSCALE`() = runBlocking {
        sondas.dns = false
        assertEquals(Conexao.SEM_TAILSCALE, conect().verificar())
        assertEquals(listOf("ayanami.exemplo.ts.net"), sondas.hosts)
        assertEquals(0, falsa.chamadas("GET /saude"))
    }

    @Test fun `saude 503 ou servidor fora vira AYANAMI_FORA e volta a OK`() = runBlocking {
        val c = conect()
        falsa.falhar("GET /saude", 503)
        assertEquals(Conexao.AYANAMI_FORA, c.verificar())
        falsa.limparFalhas()
        assertEquals(Conexao.OK, c.verificar())
        falsa.close()
        assertEquals(Conexao.AYANAMI_FORA, c.verificar())
    }

    @Test fun `vigiar verifica a cada 30 s`() = runBlocking {
        val c = conect { n -> if (n == 3) throw Parar() }
        try {
            c.vigiar()
        } catch (e: Parar) {
            // fim do roteiro
        }
        assertEquals(listOf(30_000L, 30_000L, 30_000L), esperas)
        assertEquals(3, falsa.chamadas("GET /saude"))
        assertEquals(Conexao.OK, c.estado.value)
    }

    @Test fun `refinar troca AYANAMI_FORA pelo motivo atual`() = runBlocking {
        val c = conect()
        val fora = ErroAyanami.SemConexao(Conexao.AYANAMI_FORA)
        assertSame(fora, c.refinar(fora))
        sondas.vpn = false
        c.verificar()
        assertEquals(Conexao.SEM_TAILSCALE, (c.refinar(fora) as ErroAyanami.SemConexao).tipo)
        val http = ErroAyanami.Http(500, "", "x")
        assertSame(http, c.refinar(http))
        assertEquals(Conexao.SEM_REDE, (Diagnostico.refinar(fora, Conexao.SEM_REDE) as ErroAyanami.SemConexao).tipo)
    }

    @Test fun `texto da faixa por Conexao`() {
        assertNull(Diagnostico.faixa(Conexao.OK))
        assertEquals("Sem internet.", Diagnostico.faixa(Conexao.SEM_REDE))
        assertEquals("A Ayanami não respondeu.", Diagnostico.faixa(Conexao.AYANAMI_FORA))
    }
}
