package br.com.dekasis.condessa.voz.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

class BipTest {
    @Test
    fun `120 ms a 880 Hz com rampas`() {
        val s = Bip.amostras(880, 120, 16_000, 0.5f)
        assertEquals(1920, s.size)
        assertEquals(0, s.first().toInt())
        assertTrue(abs(s.last().toInt()) < 200)
        val pico = s.maxOf { abs(it.toInt()) }
        assertTrue(pico in 16_000..16_384)
        // 880 Hz: 105,6 ciclos em 120 ms → ~211 trocas de sinal
        val trocas = (1 until s.size).count { (s[it - 1] < 0) != (s[it] < 0) }
        assertTrue(trocas in 205..215)
    }
}
