package br.com.dekasis.condessa.retrato.android

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import br.com.dekasis.condessa.retrato.logica.Animador
import br.com.dekasis.condessa.retrato.logica.Cadencia
import br.com.dekasis.condessa.retrato.logica.EstadoRetrato
import br.com.dekasis.condessa.retrato.logica.PortraitToml
import br.com.dekasis.condessa.retrato.logica.Quadro
import java.util.Random
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M13 (parte invalidação): vsync falso a 60 Hz em ns, como o `withFrameNanos` do `Pintor`. */
class MotorQuadrosTest {
    private fun rodar(estado: EstadoRetrato, hora: Int, segundos: Int, nivel: (Int) -> Float = { 0f }): Pair<Int, List<Quadro>> {
        val escritos = mutableListOf<Quadro>()
        val m = MotorQuadros(Cadencia(Animador(PortraitToml(""), Random(7)) { hora })) { escritos += it }
        val inicio = 1_000_000_000_000L
        for (i in 0 until segundos * 60) m.aoQuadro(inicio + i * 16_666_667L, estado, nivel(i))
        assertEquals(escritos.size.toLong(), m.invalidacoes)
        return escritos.size to escritos
    }

    @Test
    fun dormindo10sNoMaximo80Invalidacoes() {
        val (n, _) = rodar(EstadoRetrato.SLEEPING, 23, 10)
        assertTrue("dormindo: $n", n <= 80)
    }

    @Test
    fun quadroIgualNaoInvalida() {
        val (_, qs) = rodar(EstadoRetrato.THINKING, 14, 10)
        qs.zipWithNext().forEach { (a, b) -> assertNotEquals(a, b) }
    }

    @Test
    fun falandoInvalidaMaisQueParada() {
        val (falando, _) = rodar(EstadoRetrato.SPEAKING, 14, 5) { i -> if (i % 10 < 5) 0.9f else 0.1f }
        val (parada, _) = rodar(EstadoRetrato.IDLE, 14, 5)
        assertTrue("falando $falando ≤ parada $parada", falando > parada)
        assertTrue(falando <= 5 * 60)
    }

    @Test
    fun conterCentraOQuadrado() {
        val (esc, org) = conter(Size(1080f, 2000f), 768)
        assertEquals(1080f / 768, esc, 1e-4f)
        assertEquals(Offset(0f, (2000f - 1080f) / 2), org)
    }
}
