package br.com.dekasis.condessa.voz.logica

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * CA-M14: pacotes Opus sintéticos → páginas `OggS` com CRC certo, `OpusHead` e granule final =
 * amostras × 3. Gera `src/test/resources/ogg/escrito.ogg` (fixture lida por
 * `tests/ayanami/test_ogg_android.py`); se ela já existe, tem de sair igual byte a byte.
 */
class OggOpusEscritorTest {
    private class Pagina(val flags: Int, val granule: Long, val serial: Int, val seq: Int, val pacotes: List<ByteArray>)

    /** CRC bit a bit (independente da tabela do escritor). */
    private fun crcLento(p: ByteArray): Int {
        var c = 0
        for ((i, byte) in p.withIndex()) {
            c = c xor ((if (i in 22..25) 0 else byte.toInt() and 0xFF) shl 24)
            repeat(8) { c = if (c < 0) (c shl 1) xor 0x04C11DB7 else c shl 1 }
        }
        return c
    }

    private fun le(b: ByteArray, off: Int, n: Int): Long {
        var v = 0L
        for (i in n - 1 downTo 0) v = (v shl 8) or (b[off + i].toLong() and 0xFF)
        return v
    }

    private fun ler(arquivo: ByteArray): List<Pagina> {
        val paginas = mutableListOf<Pagina>()
        var o = 0
        val parcial = java.io.ByteArrayOutputStream()
        while (o < arquivo.size) {
            assertEquals("OggS", String(arquivo, o, 4, Charsets.US_ASCII))
            val nSeg = arquivo[o + 26].toInt() and 0xFF
            val tabela = (0 until nSeg).map { arquivo[o + 27 + it].toInt() and 0xFF }
            val tam = 27 + nSeg + tabela.sum()
            val pagina = arquivo.copyOfRange(o, o + tam)
            assertEquals(crcLento(pagina).toLong() and 0xFFFFFFFFL, le(pagina, 22, 4))
            val pacotes = mutableListOf<ByteArray>()
            var d = 27 + nSeg
            for (s in tabela) {
                parcial.write(pagina, d, s)
                d += s
                if (s < 255) {
                    pacotes += parcial.toByteArray()
                    parcial.reset()
                }
            }
            paginas += Pagina(pagina[5].toInt(), le(pagina, 6, 8), le(pagina, 14, 4).toInt(), le(pagina, 18, 4).toInt(), pacotes)
            o += tam
        }
        assertEquals(0, parcial.size())
        return paginas
    }

    /** 50 pacotes de 20 ms (1 s): TOC 0x48 (SILK WB 20 ms mono, código 0) + bytes fixos; o 11º tem 300 bytes. */
    private fun pacotesSinteticos(): List<ByteArray> = (0 until 50).map { i ->
        val n = if (i == 10) 300 else 1 + (i % 7) * 3
        ByteArray(n) { j -> if (j == 0) 0x48 else ((i * 31 + j * 7) and 0xFF).toByte() }
    }

    @Test
    fun paginasCrcCabecalhoEGranule() {
        val escritor = OggOpusEscritor(serial = 0x0C0DE55A, preSkip = 312)
        val pacotes = pacotesSinteticos()
        for (p in pacotes) assertTrue(escritor.escrever(p, 320))
        val arquivo = escritor.fechar()
        assertArrayEquals(arquivo, escritor.fechar()) // fechar de novo não muda nada

        val paginas = ler(arquivo)
        assertEquals(3, paginas.size) // OpusHead, OpusTags, 50 pacotes (1 s) numa página
        assertEquals(listOf(0, 1, 2), paginas.map { it.seq })
        assertTrue(paginas.all { it.serial == 0x0C0DE55A })
        assertEquals(listOf(0x02, 0, 0x04), paginas.map { it.flags })

        val head = paginas[0].pacotes.single()
        assertEquals(19, head.size)
        assertEquals("OpusHead", String(head, 0, 8, Charsets.US_ASCII))
        assertEquals(1, head[8].toInt()) // versão
        assertEquals(1, head[9].toInt()) // canais
        assertEquals(312L, le(head, 10, 2))
        assertEquals(16_000L, le(head, 12, 4))
        assertEquals(0L, le(head, 16, 3)) // ganho e família 0
        assertEquals("OpusTags", String(paginas[1].pacotes.single(), 0, 8, Charsets.US_ASCII))
        assertEquals(0L, paginas[0].granule)
        assertEquals(0L, paginas[1].granule)

        assertEquals(50 * 320 * 3L, paginas.last().granule) // amostras a 16 kHz × 3
        val lidos = paginas.drop(2).flatMap { it.pacotes }
        assertEquals(pacotes.size, lidos.size)
        pacotes.zip(lidos).forEach { (a, b) -> assertArrayEquals(a, b) }
        assertTrue(arquivo.size <= 4096)

        val fixture = File("src/test/resources/ogg/escrito.ogg")
        if (fixture.exists()) {
            assertArrayEquals("fixture desatualizada: apague e rode de novo", fixture.readBytes(), arquivo)
        } else {
            fixture.parentFile.mkdirs()
            fixture.writeBytes(arquivo)
        }
    }

    @Test
    fun muitosPacotesViramVariasPaginas() {
        val escritor = OggOpusEscritor(serial = 7)
        repeat(120) { assertTrue(escritor.escrever(ByteArray(40) { 0x48 }, 320)) }
        val paginas = ler(escritor.fechar())
        assertEquals(2 + 3, paginas.size) // 50 + 50 + 20
        assertEquals(listOf(50 * 960L, 100 * 960L, 120 * 960L), paginas.drop(2).map { it.granule })
        assertEquals(listOf(0, 0, 0x04), paginas.drop(2).map { it.flags })
        assertEquals(120 * 960L, escritor.granuleAtual)
    }

    @Test
    fun tetoRecusaPacote() {
        val escritor = OggOpusEscritor(serial = 1, tetoBytes = 600)
        var aceitos = 0
        while (escritor.escrever(ByteArray(100) { 0x48 }, 320)) aceitos++
        assertTrue(aceitos in 1..5)
        val arquivo = escritor.fechar()
        assertTrue(arquivo.size <= 600)
        assertEquals(aceitos, ler(arquivo).drop(2).sumOf { it.pacotes.size })
        assertFalse(runCatching { escritor.escrever(byteArrayOf(0x48), 320) }.isSuccess)
    }

    @Test
    fun preSkipDoCsd1EmNanossegundos() {
        // 6 500 000 ns (6,5 ms) → 312 amostras a 48 kHz
        val ns = 6_500_000L
        val csd1 = ByteArray(8) { (ns ushr (8 * it)).toByte() }
        assertEquals(312, OggOpusEscritor.preSkipDoCsd1(csd1))
        assertEquals(null, OggOpusEscritor.preSkipDoCsd1(ByteArray(4)))
    }
}
