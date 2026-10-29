package br.com.dekasis.condessa.retrato.android

import br.com.dekasis.condessa.retrato.logica.ResultadoRetrato
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.security.MessageDigest
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** CA-M12 (parte `RetratoCache`): Ayanami falsa em memória (arte sintética: bytes de mentira). */
class RetratoCacheTest {
    private lateinit var raiz: File

    @Before fun antes() { raiz = Files.createTempDirectory("retrato").toFile() }

    @After fun depois() { raiz.deleteRecursively() }

    private fun sha(b: ByteArray) = MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

    private fun zip(arquivos: Map<String, ByteArray>): ByteArray {
        val bos = ByteArrayOutputStream()
        ZipOutputStream(bos).use { z ->
            arquivos.forEach { (n, d) -> z.putNextEntry(ZipEntry(n)); z.write(d); z.closeEntry() }
        }
        return bos.toByteArray()
    }

    /** Pacote sintético no formato da M1.3 (`ayanami/retrato.py`); [estragar] troca o conteúdo depois do sha. */
    private fun pacote(versao: String, lado: Int, estragar: String? = null, extra: Map<String, ByteArray> = emptyMap()): ByteArray {
        val arqs = linkedMapOf(
            "camadas/fundo_busto.webp" to "fundo-$versao".toByteArray(),
            "camadas/corpo.webp" to "corpo-$versao".toByteArray(),
            "olhos/B1.webp" to "olho".toByteArray(),
            "bocas/C1.webp" to "boca".toByteArray(),
            "portrait.toml" to "[states]\n".toByteArray(),
        )
        val shas = arqs.entries.joinToString(",") { (n, d) -> "\"$n\":\"${sha(d)}\"" }
        val manifesto = """{"v":1,"versao":"$versao","lado":$lado,"base":1024,
            "camadas":[{"id":"fundo_busto","arq":"camadas/fundo_busto.webp","x":0,"y":0,"w":$lado,"h":$lado,"grupo":"busto"},
                       {"id":"corpo","arq":"camadas/corpo.webp","x":0,"y":0,"w":$lado,"h":$lado,"grupo":"busto"},
                       {"id":"olhos","grupo":"busto"},{"id":"boca","grupo":"busto"}],
            "olhos":{"B1":{"arq":"olhos/B1.webp","x":301,"y":288,"w":170,"h":60}},
            "bocas":{"C1":{"arq":"bocas/C1.webp","x":350,"y":402,"w":70,"h":38}},
            "sha256":{$shas}}"""
        if (estragar != null) arqs[estragar] = "estragado".toByteArray()
        return zip(linkedMapOf("manifesto.json" to manifesto.toByteArray()) + arqs + extra)
    }

    /** Ayanami falsa: serve [zips] por lado, com `Range` e um corte opcional no meio. */
    private inner class Falsa : OrigemRetrato {
        var versao: String? = "v1"
        var zips: Map<Int, ByteArray> = emptyMap()
        var modelos: ByteArray? = null
        var cortarEm: Long? = null
        val pedidos = mutableListOf<Pair<Int, Long>>()

        override suspend fun versao(): VersaoRemota? = versao?.let { v ->
            VersaoRemota(v, zips.mapValues { (_, z) -> ArquivoRemoto(sha(z), z.size.toLong()) },
                modelos?.let { ArquivoRemoto(sha(it), it.size.toLong()) })
        }

        override suspend fun baixarPacote(lado: Int, destino: File, aPartirDe: Long): Long {
            pedidos += lado to aPartirDe
            val z = zips.getValue(lado)
            val ate = cortarEm?.coerceAtMost(z.size.toLong()) ?: z.size.toLong()
            if (aPartirDe == 0L) destino.writeBytes(ByteArray(0))
            destino.appendBytes(z.copyOfRange(aPartirDe.toInt(), ate.toInt()))
            cortarEm?.let { cortarEm = null; throw IOException("corte") }
            return destino.length()
        }

        override suspend fun baixarModelos(destino: File): Long {
            destino.writeBytes(modelos!!); return destino.length()
        }
    }

    private fun cache(f: Falsa, medida: Boolean = false) =
        RetratoCache(raiz, f, { medida }, Dispatchers.Unconfined).apply { alturaUtilPx = 1000 }

    @Test
    fun primeiraAberturaBaixaExtraiEVersaoIgualNaoBaixa() = runBlocking {
        val f = Falsa().apply { zips = mapOf(512 to pacote("v1", 512), 768 to pacote("v1", 768)) }
        val c = cache(f)
        assertNull(c.atual())
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizar(false))
        val p = c.atual()!!
        assertEquals("v1", p.versao)
        assertEquals(512, p.lado)
        assertEquals(listOf(512 to 0L), f.pedidos)
        assertTrue(File(p.dir, "olhos/B1.webp").isFile)
        assertFalse(File(raiz, "retrato/tmp.zip").exists())
        assertEquals(ResultadoRetrato.ATUAL, c.atualizar(false))
        assertEquals(1, f.pedidos.size)
        // outro processo (cache novo) acha o ponteiro
        assertEquals("v1", cache(f).atual()?.versao)
    }

    @Test
    fun ladoGrandeComTelaAlta() = runBlocking {
        val f = Falsa().apply { zips = mapOf(512 to pacote("v1", 512), 768 to pacote("v1", 768)) }
        val c = cache(f).apply { alturaUtilPx = 1100 }
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizar(false))
        assertEquals(768, c.atual()?.lado)
    }

    @Test
    fun versaoNovaTrocaEApagaAVelha() = runBlocking {
        val f = Falsa().apply { zips = mapOf(512 to pacote("v1", 512)) }
        val c = cache(f)
        c.atualizar(false)
        val velha = c.atual()!!.dir
        f.versao = "v2"; f.zips = mapOf(512 to pacote("v2", 512))
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizar(false))
        assertEquals("v2", c.atual()?.versao)
        assertFalse(velha.exists())
        assertEquals(setOf("v2-512", "atual"), File(raiz, "retrato").list()!!.toSet())
    }

    @Test
    fun shaErradoDeArquivoDaErroApagaANovaEMantemAAnterior() = runBlocking {
        val f = Falsa().apply { zips = mapOf(512 to pacote("v1", 512)) }
        val c = cache(f)
        c.atualizar(false)
        f.versao = "v2"; f.zips = mapOf(512 to pacote("v2", 512, estragar = "camadas/corpo.webp"))
        assertEquals(ResultadoRetrato.ERRO, c.atualizar(false))
        assertEquals("v1", c.atual()?.versao)
        assertEquals(setOf("v1-512", "atual"), File(raiz, "retrato").list()!!.toSet())
    }

    @Test
    fun shaErradoDoZipDaErro() = runBlocking {
        val f = object : OrigemRetrato {
            val z = pacote("v1", 512)
            override suspend fun versao() = VersaoRemota("v1", mapOf(512 to ArquivoRemoto("0".repeat(64), z.size.toLong())), null)
            override suspend fun baixarPacote(lado: Int, destino: File, aPartirDe: Long): Long { destino.writeBytes(z); return z.size.toLong() }
            override suspend fun baixarModelos(destino: File) = 0L
        }
        val c = RetratoCache(raiz, f, { false }, Dispatchers.Unconfined)
        assertEquals(ResultadoRetrato.ERRO, c.atualizar(false))
        assertNull(c.atual())
        assertFalse(File(raiz, "retrato/tmp.zip").exists())
    }

    @Test
    fun zipComPontoPontoERecusado() = runBlocking {
        val f = Falsa().apply { zips = mapOf(512 to pacote("v1", 512, extra = mapOf("../fora.txt" to "x".toByteArray()))) }
        val c = cache(f)
        assertEquals(ResultadoRetrato.ERRO, c.atualizar(false))
        assertNull(c.atual())
        assertFalse(File(raiz, "fora.txt").exists())
        assertEquals(emptySet<String>(), File(raiz, "retrato").list()!!.toSet())
    }

    @Test
    fun extrairSeguroRecusaAbsolutoEBarraInvertida() {
        for (nome in listOf("/etc/x", "a\\..\\b", "c:/x", "a/../../b")) {
            val z = File(raiz, "z.zip").apply { writeBytes(zip(mapOf(nome to byteArrayOf(1)))) }
            assertFalse(nome, RetratoCache.extrairSeguro(z, File(raiz, "d")))
        }
        val z = File(raiz, "z.zip").apply { writeBytes(zip(mapOf("a.bin" to ByteArray(2048)))) }
        assertFalse(RetratoCache.extrairSeguro(z, File(raiz, "e"), teto = 1024))
    }

    @Test
    fun rangeRetomaDepoisDeCorte() = runBlocking {
        val z = pacote("v1", 512)
        val f = Falsa().apply { zips = mapOf(512 to z); cortarEm = (z.size / 2).toLong() }
        val c = cache(f)
        assertEquals(ResultadoRetrato.ERRO, c.atualizar(false))
        assertEquals((z.size / 2).toLong(), File(raiz, "retrato/tmp.zip").length())
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizar(false))
        assertEquals(listOf(512 to 0L, 512 to (z.size / 2).toLong()), f.pedidos)
        assertEquals("v1", c.atual()?.versao)
    }

    @Test
    fun tmpDeOutraVersaoNaoERetomado() = runBlocking {
        val f = Falsa().apply { zips = mapOf(512 to pacote("v1", 512)); cortarEm = 100 }
        val c = cache(f)
        c.atualizar(false)
        f.versao = "v2"; f.zips = mapOf(512 to pacote("v2", 512))
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizar(false))
        assertEquals(0L, f.pedidos.last().second)
    }

    @Test
    fun quatroGPerguntaAntes() = runBlocking {
        val z = pacote("v1", 512)
        val f = Falsa().apply { zips = mapOf(512 to z) }
        val c = cache(f, medida = true)
        assertEquals(ResultadoRetrato.SEM_ARTE, c.atualizar(false))
        assertTrue(f.pedidos.isEmpty())
        assertEquals(z.size.toLong(), c.perguntaMovel.value)
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizar(true))
        assertNull(c.perguntaMovel.value)
        assertEquals("Baixar a arte (≈ 12 MB) pelo 4G?", RetratoCache.fraseMovel(12L * 1024 * 1024 + 100))
    }

    @Test
    fun semArteEFalhaDeRede() = runBlocking {
        val f = Falsa().apply { versao = null }
        assertEquals(ResultadoRetrato.SEM_ARTE, cache(f).atualizar(false))
        val quebrada = object : OrigemRetrato {
            override suspend fun versao(): VersaoRemota? = throw IOException("fora")
            override suspend fun baixarPacote(lado: Int, destino: File, aPartirDe: Long) = 0L
            override suspend fun baixarModelos(destino: File) = 0L
        }
        assertEquals(ResultadoRetrato.ERRO, RetratoCache(raiz, quebrada, { false }, Dispatchers.Unconfined).atualizar(false))
    }

    @Test
    fun modelosMesmoFluxo() = runBlocking {
        val onnx = "onnx-falso".toByteArray()
        val json = """{"v":1,"limiar":0.6,"patience":3,"gate_dbfs":-50,"sha256":{"condessa.onnx":"${sha(onnx)}"}}"""
        val f = Falsa().apply { modelos = zip(mapOf("modelos.json" to json.toByteArray(), "condessa.onnx" to onnx)) }
        val c = cache(f)
        assertNull(c.modelosAtuais())
        assertEquals(ResultadoRetrato.BAIXADO, c.atualizarModelos(false))
        val dir = c.modelosAtuais()!!
        assertEquals(sha(f.modelos!!), dir.name)
        assertTrue(File(dir, "condessa.onnx").isFile)
        assertEquals(ResultadoRetrato.ATUAL, c.atualizarModelos(false))
        val ruim = """{"v":1,"sha256":{"condessa.onnx":"${"0".repeat(64)}"}}"""
        f.modelos = zip(mapOf("modelos.json" to ruim.toByteArray(), "condessa.onnx" to onnx))
        assertEquals(ResultadoRetrato.ERRO, c.atualizarModelos(false))
        assertEquals(dir, c.modelosAtuais())
    }

    @Test
    fun escolhaDoLado() {
        assertEquals(512, RetratoCache.ladoPara(1099))
        assertEquals(768, RetratoCache.ladoPara(1100))
        assertEquals(768, RetratoCache.escolherLado(512, setOf(768)))
        assertEquals(512, RetratoCache.escolherLado(512, setOf(512, 768)))
        assertNull(RetratoCache.escolherLado(512, emptySet()))
    }
}
