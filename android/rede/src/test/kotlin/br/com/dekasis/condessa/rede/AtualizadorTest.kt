package br.com.dekasis.condessa.rede

import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.ApkRecusado
import br.com.dekasis.condessa.rede.android.AtualizadorReal
import br.com.dekasis.condessa.rede.android.CofreArquivo
import br.com.dekasis.condessa.rede.android.EstadoUpdate
import br.com.dekasis.condessa.rede.android.InfoApk
import br.com.dekasis.condessa.rede.android.PlataformaApk
import br.com.dekasis.condessa.rede.android.PoliticaHost
import br.com.dekasis.condessa.rede.logica.VerificaApk
import br.com.dekasis.condessa.rede.logica.VerificaApk.Resultado
import br.com.dekasis.condessa.rede.logica.VersaoApp
import br.com.dekasis.condessa.rede.teste.AyanamiFalsa
import java.io.File
import java.nio.file.Files
import java.security.MessageDigest
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private val CHAVE: SecretKey = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
private val LOCAL = PoliticaHost(exigirHttps = false, sufixo = null)
private const val PACOTE = "br.com.dekasis.condessa"
private val CERT = "c".repeat(64)
private val SHA_APK = VerificaApk.hex(MessageDigest.getInstance("SHA-256").digest(AyanamiFalsa.APK))

/** CA-M23 e CA-M24 (spec §7): JVM com Ayanami falsa e disco temporário (sem Robolectric no cache offline). */
class AtualizadorTest {
    private lateinit var dir: File
    private lateinit var falsa: AyanamiFalsa
    private lateinit var api: ApiAyanami
    private val dormindo = MutableStateFlow(true)
    private val instalados = mutableListOf<File>()
    private val logs = mutableListOf<String>()
    private var instalado = InfoApk(PACOTE, 5, listOf(CERT))
    private var doArquivo: InfoApk? = InfoApk(PACOTE, 7, listOf(CERT))

    private val plataforma = object : PlataformaApk {
        override fun instalado() = instalado
        override fun lerArquivo(apk: File) = doArquivo
    }

    private fun atualizador() =
        AtualizadorReal(api, File(dir, "update"), plataforma, { instalados += it }, dormindo, { logs += it })

    private fun versao(sha: String = SHA_APK, vc: Int = 7, cert: String = CERT) =
        VersaoApp(vc, "0.7.0", sha, AyanamiFalsa.APK.size.toLong(), 1, "", "2026-10-29T10:00:00Z", cert)

    @Before fun antes() = runTest {
        dir = Files.createTempDirectory("update").toFile()
        falsa = AyanamiFalsa().iniciar()
        api = ApiAyanami(CofreArquivo(File(dir, "cofre.bin")) { CHAVE }, politica = LOCAL)
        api.trocarCodigo(falsa.base, AyanamiFalsa.CODIGO, "celular-pedro")
    }

    @After fun depois() {
        falsa.close()
        dir.deleteRecursively()
    }

    // --- CA-M23 ----------------------------------------------------------------------------

    @Test fun `CA-M23 confere da 5 resultados`() {
        val v = versao()
        val c = listOf(CERT)
        assertEquals(Resultado.OK, VerificaApk.confere(v, SHA_APK.uppercase(), c, PACOTE, c, PACOTE, 7))
        assertEquals(Resultado.SHA, VerificaApk.confere(v, "0".repeat(64), c, PACOTE, c, PACOTE, 7))
        assertEquals(Resultado.CERT, VerificaApk.confere(v, SHA_APK, listOf("d".repeat(64)), PACOTE, c, PACOTE, 7))
        assertEquals(Resultado.PACOTE, VerificaApk.confere(v, SHA_APK, c, "com.outro", c, PACOTE, 7))
        assertEquals(Resultado.VERSAO, VerificaApk.confere(v, SHA_APK, c, PACOTE, c, PACOTE, 6))
        // cert_sha256 anunciado fora do conjunto do arquivo também é CERT
        assertEquals(Resultado.CERT, VerificaApk.confere(versao(cert = "e".repeat(64)), SHA_APK, c, PACOTE, c, PACOTE, 7))
    }

    @Test fun `CA-M23 OK guarda o arquivo e nao-OK apaga`() = runTest {
        val ok = atualizador().baixarEConferir(versao())
        assertTrue(ok.exists())
        assertEquals("condessa-7.apk", ok.name)
        assertEquals(SHA_APK, VerificaApk.sha256Hex(ok))

        val casos = listOf<Pair<Resultado, () -> VersaoApp>>(
            Resultado.SHA to { versao(sha = "0".repeat(64), vc = 8) },
            Resultado.CERT to { doArquivo = InfoApk(PACOTE, 9, listOf("d".repeat(64))); versao(vc = 9) },
            Resultado.PACOTE to { doArquivo = InfoApk("com.outro", 10, listOf(CERT)); versao(vc = 10) },
            Resultado.VERSAO to { doArquivo = InfoApk(PACOTE, 3, listOf(CERT)); versao(vc = 11) },
        )
        for ((esperado, montar) in casos) {
            val v = montar()
            val e = runCatching { atualizador().baixarEConferir(v) }.exceptionOrNull()
            assertTrue("$esperado: $e", e is ApkRecusado && e.motivo == esperado)
            assertFalse(File(dir, "update/condessa-${v.versionCode}.apk").exists())
            assertEquals("update_recusado:${esperado.name.lowercase()}", logs.last())
        }
        assertFalse("o OK antigo sai quando chega outra versão", ok.exists())
    }

    @Test fun `versao recusada nao volta a ser oferecida so a proxima`() = runTest {
        doArquivo = InfoApk("com.outro", 7, listOf(CERT))
        runCatching { atualizador().baixarEConferir(versao()) }
        assertEquals(EstadoUpdate.Nada, atualizador().verificar())
        val antes = falsa.chamadas("GET /v1/app/apk")
        assertTrue(runCatching { atualizador().baixarEConferir(versao()) }.exceptionOrNull() is ApkRecusado)
        assertEquals(antes, falsa.chamadas("GET /v1/app/apk"))
    }

    // --- CA-M24 ----------------------------------------------------------------------------

    @Test fun `CA-M24 versionCode igual nao baixa`() = runTest {
        instalado = InfoApk(PACOTE, 7, listOf(CERT))
        assertEquals(EstadoUpdate.Nada, atualizador().verificar())
        assertEquals(0, falsa.chamadas("GET /v1/app/apk"))
    }

    @Test fun `CA-M24 maior baixa com Range depois de corte simulado`() = runTest {
        val a = atualizador()
        val estado = a.verificar()
        assertTrue(estado is EstadoUpdate.Disponivel)
        falsa.cortar("GET /v1/app/apk", 4_000)
        val apk = a.baixarEConferir(versao())
        assertTrue(apk.readBytes().contentEquals(AyanamiFalsa.APK))
        assertEquals("bytes=4000-", falsa.pedidos.last().headers["Range"])
        assertEquals(2, falsa.chamadas("GET /v1/app/apk"))
    }

    @Test fun `CA-M24 em FALANDO nao instala ate DORMINDO`() = runTest {
        val a = atualizador()
        val apk = a.baixarEConferir(versao())
        dormindo.value = false
        val job = launch { a.instalar(apk) }
        advanceUntilIdle()
        assertTrue(instalados.isEmpty())
        dormindo.value = true
        advanceUntilIdle()
        job.join()
        assertEquals(listOf(apk), instalados)
    }

    @Test fun `CA-M24 minimo maior que instalado liga o bloqueio`() = runTest {
        instalado = InfoApk(PACOTE, 0, listOf(CERT))
        val a = atualizador()
        assertTrue(a.verificar() is EstadoUpdate.Obrigatoria)
        assertTrue(a.bloqueio.value)
        instalado = InfoApk(PACOTE, 7, listOf(CERT))
        a.verificar()
        assertFalse(a.bloqueio.value)
    }

    @Test fun `CA-M24 404 em app versao e nada publicado sem erro`() = runTest {
        falsa.semVersaoApp = true
        val a = atualizador()
        assertEquals(EstadoUpdate.Nada, a.verificar())
        assertFalse(a.bloqueio.value)
        assertEquals(0, falsa.chamadas("GET /v1/app/apk"))
    }
}
