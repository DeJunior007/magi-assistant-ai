package br.com.dekasis.condessa.voz.logica

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M15: mesma tabela de casos de `tests/satellite/test_wake.py`, com detector falso. */
class WakeSpotterTest {
    private class DetectorFalso(var notas: List<Float>) : DetectorWake {
        var chamadas = 0
        var reinicios = 0
        val tamanhos = mutableListOf<Int>()
        private var i = 0

        override fun processar(bloco: ShortArray): Float {
            chamadas++
            tamanhos += bloco.size
            val n = notas.getOrElse(i) { 0f }
            i++
            return n
        }

        override fun reiniciar() {
            reinicios++
        }

        fun trocar(novas: List<Float>) {
            notas = novas
            i = 0
        }
    }

    private val silencio = ShortArray(Nivel.AMOSTRAS_BLOCO)
    private val alto = ShortArray(Nivel.AMOSTRAS_BLOCO) { 1000 }

    private fun rodar(sp: WakeSpotter, n: Int) = (0 until n).map { sp.alimentar(silencio, it * 80L) }

    @Test
    fun ativaNoLimiarERespeitaRecarga() {
        val det = DetectorFalso(listOf(0.1f, 0.6f, 0.9f, 0.9f, 0.9f, 0.0f))
        val sp = WakeSpotter(det, limiar = 0.5f, paciencia = 1, recargaMs = 1000, portao = null)
        val saida = rodar(sp, 6)
        assertEquals(listOf(1), saida.indices.filter { saida[it] != null })
        assertEquals(0.6f, saida[1]!!.nota, 1e-6f)
        assertEquals(80L, saida[1]!!.instanteMs)
        assertEquals(1, det.reinicios)
        det.trocar(listOf(0.9f)) // depois da recarga (1 s) ativa de novo
        assertNotNull(sp.alimentar(silencio, 1200))
    }

    @Test
    fun pacienciaExigeBlocosSeguidos() {
        val det = DetectorFalso(listOf(0.7f, 0.2f, 0.7f, 0.8f, 0.0f))
        val sp = WakeSpotter(det, limiar = 0.5f, paciencia = 2, portao = null)
        val saida = rodar(sp, 5)
        assertEquals(listOf(3), saida.indices.filter { saida[it] != null })
        assertEquals(0.8f, saida[3]!!.nota, 1e-6f)
    }

    @Test
    fun padraoDaSpecPaciencia3Limiar06Recarga2s() {
        val det = DetectorFalso(listOf(0.7f, 0.7f, 0.5f, 0.7f, 0.65f, 0.9f, 0.9f, 0.9f, 0.9f))
        val sp = WakeSpotter(det, portao = null)
        assertEquals(0.6f, sp.limiar)
        val saida = rodar(sp, 9)
        assertEquals(listOf(5), saida.indices.filter { saida[it] != null })
        assertEquals(0.9f, saida[5]!!.nota, 1e-6f)
        det.trocar(listOf(0.9f, 0.9f, 0.9f))
        // 400 + 2000 ms de recarga: ainda mudo em 2320, volta a contar em 2400
        assertNull(sp.alimentar(silencio, 2320))
        assertNull(sp.alimentar(silencio, 2400))
        assertNull(sp.alimentar(silencio, 2480))
        det.trocar(listOf(0.9f))
        assertNotNull(sp.alimentar(silencio, 2560))
    }

    @Test
    fun limiarRecarregavel() {
        val det = DetectorFalso(listOf(0.6f, 0.6f))
        val sp = WakeSpotter(det, limiar = 0.7f, paciencia = 1, portao = null)
        assertNull(sp.alimentar(silencio, 0))
        sp.limiar = 0.55f
        assertNotNull(sp.alimentar(silencio, 80))
        val erro = runCatching { sp.limiar = 1.5f }.exceptionOrNull()
        assertTrue(erro is IllegalArgumentException)
        assertTrue(runCatching { WakeSpotter(det, limiar = 0f) }.exceptionOrNull() is IllegalArgumentException)
    }

    @Test
    fun desligadoNaoProcessa() {
        val det = DetectorFalso(listOf(0.9f))
        val sp = WakeSpotter(det, ligado = false)
        assertNull(sp.alimentar(alto, 0))
        assertEquals(0, det.chamadas)
    }

    @Test
    fun nivelDbfs() {
        assertEquals(-120.0, Nivel.dbfs(silencio), 0.0)
        assertEquals(0.0, Nivel.dbfs(ShortArray(Nivel.AMOSTRAS_BLOCO) { 32767 }), 0.01)
        assertEquals(-40.0, Nivel.dbfs(ShortArray(Nivel.AMOSTRAS_BLOCO) { 328 }), 0.1)
    }

    @Test
    fun portaoPulaSilencioEEntregaContexto() {
        val det = DetectorFalso(emptyList())
        val sp = WakeSpotter(det, portao = PortaoEnergia(limiarDbfs = -50.0))
        repeat(20) { sp.alimentar(silencio, it * 80L) } // 1,6 s de silêncio: nada roda
        assertEquals(emptyList<Int>(), det.tamanhos)
        assertEquals(20, sp.pulados)
        sp.alimentar(alto, 1600) // abre: 16 blocos de contexto de uma vez + o bloco atual
        assertEquals(listOf(16 * Nivel.AMOSTRAS_BLOCO, Nivel.AMOSTRAS_BLOCO), det.tamanhos)
        sp.alimentar(silencio, 1680) // silêncio dentro da janela de 2 s continua passando
        assertEquals(3, det.tamanhos.size)
        assertEquals(Nivel.AMOSTRAS_BLOCO, det.tamanhos.last())
        sp.alimentar(silencio, 3700) // depois de 2 s, fecha
        assertEquals(3, det.tamanhos.size)
    }

    @Test
    fun portaoFechadoQuebraASequencia() {
        val det = DetectorFalso(listOf(0.9f, 0.9f, 0.9f))
        val sp = WakeSpotter(det, portao = PortaoEnergia(hangoverMs = 0))
        assertNull(sp.alimentar(alto, 0))
        assertNull(sp.alimentar(alto, 80))
        assertNull(sp.alimentar(silencio, 160)) // fechado: zera a sequência
        assertEquals(0f, sp.ultimaNota)
        assertNull(sp.alimentar(alto, 240))
    }
}
