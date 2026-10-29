package br.com.dekasis.condessa.voz.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.ByteArrayOutputStream

class CodificadorOpusTest {
    private fun u64(v: Long) = ByteArray(8) { i -> (v ushr (8 * i)).toByte() }

    private fun opusHead(preSkip: Int) = "OpusHead".toByteArray() + byteArrayOf(
        1, 1, preSkip.toByte(), (preSkip shr 8).toByte(), 0x80.toByte(), 0x3E, 0, 0, 0, 0, 0,
    )

    @Test
    fun `pre_skip do blob AOPUSHDR do C2 vem do AOPUSDLY`() {
        val head = opusHead(999)
        val blob = ByteArrayOutputStream().apply {
            write("AOPUSHDR".toByteArray()); write(u64(head.size.toLong())); write(head)
            write("AOPUSDLY".toByteArray()); write(u64(8)); write(u64(6_500_000)) // 6,5 ms
            write("AOPUSPRL".toByteArray()); write(u64(8)); write(u64(80_000_000))
        }.toByteArray()
        assertEquals(312, CodificadorOpus.preSkipDaConfig(blob))
    }

    @Test
    fun `sem AOPUSDLY usa o OpusHead do blob`() {
        val head = opusHead(356)
        val blob = "AOPUSHDR".toByteArray() + u64(head.size.toLong()) + head
        assertEquals(356, CodificadorOpus.preSkipDaConfig(blob))
    }

    @Test
    fun `OpusHead puro, csd-1 de 8 bytes e lixo`() {
        assertEquals(312, CodificadorOpus.preSkipDaConfig(opusHead(312)))
        assertEquals(312, CodificadorOpus.preSkipDaConfig(u64(6_500_000)))
        assertNull(CodificadorOpus.preSkipDaConfig(byteArrayOf(1, 2, 3)))
        assertNull(CodificadorOpus.preSkipDaConfig("AOPUSHDR".toByteArray() + u64(9999)))
    }

    @Test
    fun `amostras a 16 kHz pelo TOC`() {
        fun toc(cfg: Int, codigo: Int) = ((cfg shl 3) or codigo).toByte()
        assertEquals(320, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(31, 0)))) // CELT 20 ms
        assertEquals(320, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(1, 0)))) // SILK 20 ms
        assertEquals(960, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(3, 0)))) // SILK 60 ms
        assertEquals(320, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(13, 0)))) // híbrido 20 ms
        assertEquals(640, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(31, 1)))) // 2 quadros
        assertEquals(480, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(18, 3), 3))) // 3 × 10 ms
        assertEquals(40, CodificadorOpus.amostrasDoPacote(byteArrayOf(toc(16, 0)))) // 2,5 ms
        assertEquals(0, CodificadorOpus.amostrasDoPacote(ByteArray(0)))
    }
}
