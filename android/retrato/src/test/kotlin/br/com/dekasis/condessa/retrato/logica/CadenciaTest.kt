package br.com.dekasis.condessa.retrato.logica

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Random

/** CA-M13 (parte `fpsAlvo`): relógio falso a 120 Hz, conta as invalidações. */
class CadenciaTest {
    private fun invalidacoes(estado: EstadoRetrato, hora: Int, segundos: Int, nivel: (Double) -> Float = { 0f }): Int {
        val c = Cadencia(Animador(PortraitToml(""), Random(5)) { hora })
        var n = 0
        for (i in 0 until segundos * 120) {
            val t = 50.0 + i / 120.0
            if (c.passo(estado, nivel(t), t) != null) n++
        }
        return n
    }

    @Test
    fun fpsAlvo() {
        var hora = 2
        val a = Animador(PortraitToml(""), Random(1)) { hora }
        assertEquals(60, a.fpsAlvo(EstadoRetrato.SPEAKING, false))
        assertEquals(60, a.fpsAlvo(EstadoRetrato.IDLE, true))
        assertEquals(30, a.fpsAlvo(EstadoRetrato.IDLE, false))
        assertEquals(30, a.fpsAlvo(EstadoRetrato.THINKING, false))
        assertEquals(8, a.fpsAlvo(EstadoRetrato.SLEEPING, false))
        hora = 14
        assertEquals(30, a.fpsAlvo(EstadoRetrato.SLEEPING, false))
    }

    @Test
    fun dormindoANoite10sNoMaximo80Quadros() {
        val n = invalidacoes(EstadoRetrato.SLEEPING, 23, 10)
        assertTrue("dormindo 10 s: $n invalidações", n <= 80)
    }

    @Test
    fun quadroIgualNaoInvalida() {
        val sem = PortraitToml("breath_px = 0")
        val c = Cadencia(Animador(sem, Random(9)) { 3 })
        assertTrue(c.passo(EstadoRetrato.SLEEPING, 0f, 0.0) != null)
        for (i in 1..80) assertNull("t=${i / 8.0}", c.passo(EstadoRetrato.SLEEPING, 0f, i / 8.0))
    }

    @Test
    fun paradaAte30EFalandoAte60PorSegundo() {
        val parada = invalidacoes(EstadoRetrato.IDLE, 12, 10)
        assertTrue("parada: $parada", parada in 250..320) // 30 fps + piscadas a 60
        val fala = invalidacoes(EstadoRetrato.SPEAKING, 12, 10) { t -> ((t * 7) % 1.0).toFloat() }
        assertTrue("falando: $fala", fala in 550..600)
    }
}
