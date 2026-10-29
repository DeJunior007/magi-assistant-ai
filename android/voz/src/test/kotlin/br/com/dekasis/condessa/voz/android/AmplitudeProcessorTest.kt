package br.com.dekasis.condessa.voz.android

import androidx.media3.common.C
import androidx.media3.common.audio.AudioProcessor
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.sin

class AmplitudeProcessorTest {
    private val taxa = 48_000

    private fun seno(amp: Double, ms: Int): ShortArray =
        ShortArray(taxa * ms / 1000) { i -> (amp * 32767 * sin(2 * PI * 440 * i / taxa)).toInt().toShort() }

    private fun processador(): AmplitudeProcessor = AmplitudeProcessor().also {
        it.configure(AudioProcessor.AudioFormat(taxa, 1, C.ENCODING_PCM_16BIT))
        it.flush()
    }

    private fun AmplitudeProcessor.passar(pcm: ShortArray): ShortArray {
        val b = ByteBuffer.allocateDirect(pcm.size * 2).order(ByteOrder.nativeOrder())
        b.asShortBuffer().put(pcm)
        queueInput(b)
        val out = output.order(ByteOrder.nativeOrder()).asShortBuffer()
        return ShortArray(out.remaining()).also { out.get(it) }
    }

    @Test
    fun `passa o PCM adiante sem mudar`() {
        val p = processador()
        val pcm = seno(0.3, 100)
        assertArrayEquals(pcm, p.passar(pcm))
    }

    @Test
    fun `RMS normalizado entre o piso e o pico movel`() {
        val p = processador()
        p.passar(ShortArray(taxa / 2)) // 0,5 s de silêncio
        p.passar(seno(0.5, 500)) // −9 dBFS: o pico
        p.passar(seno(0.05, 500)) // −29 dBFS
        assertEquals(0f, p.nivelEm(250_000), 1e-6f)
        assertEquals(1f, p.nivelEm(700_000), 0.01f)
        // (−29 + 50) / (−9 + 50) ≈ 0,51
        assertEquals(21.0 / 41.0, p.nivelEm(1_200_000).toDouble(), 0.02)
    }

    @Test
    fun `nivel atrasado ate a posicao do som que sai`() {
        val p = processador()
        p.passar(ShortArray(taxa / 2))
        p.passar(seno(0.5, 500))
        // Todo o PCM já foi decodificado, mas o fone ainda está tocando o silêncio.
        assertEquals(0f, p.nivelEm(0), 1e-6f)
        assertEquals(0f, p.nivelEm(479_999), 1e-6f)
        assertEquals(1f, p.nivelEm(500_000), 0.01f)
        // Posição parada: repete o último nível.
        assertEquals(1f, p.nivelEm(500_000), 0.01f)
    }

    @Test
    fun `pico movel esquece o grito depois de 1,5 s`() {
        val p = processador()
        p.passar(seno(0.5, 200))
        p.passar(seno(0.05, 2000))
        assertTrue(p.nivelEm(300_000) < 0.6f)
        assertEquals(1f, p.nivelEm(2_100_000), 0.01f)
    }

    @Test
    fun `abaixo do piso e zero e flush zera a fila`() {
        val p = processador()
        p.passar(seno(0.5, 100))
        p.passar(seno(0.001, 100)) // ≈ −63 dBFS
        assertEquals(0f, p.nivelEm(150_000), 1e-6f)
        p.flush()
        assertEquals(0f, p.nivelEm(10_000_000), 1e-6f)
    }
}
