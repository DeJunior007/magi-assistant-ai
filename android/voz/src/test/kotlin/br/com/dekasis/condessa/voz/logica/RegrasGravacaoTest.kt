package br.com.dekasis.condessa.voz.logica

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** CA-M16: regras de gravação com relógio falso (blocos de 80 ms). */
class RegrasGravacaoTest {
    private val silencio = ShortArray(Nivel.AMOSTRAS_BLOCO)
    private val fala = ShortArray(Nivel.AMOSTRAS_BLOCO) { if (it % 2 == 0) 3000 else -3000 }

    /** Alimenta blocos a partir de `deMs` até acabar ou chegar em `ateMs`; devolve (fim, instante). */
    private fun gravar(r: RegrasGravacao, deMs: Long, ateMs: Long, bloco: (Long) -> ShortArray): Pair<FimGravacao?, Long> {
        var t = deMs
        while (t <= ateMs) {
            r.bloco(bloco(t), t)?.let { return it to t }
            t += Nivel.BLOCO_MS
        }
        return null to t
    }

    @Test
    fun menosDe400msViraNull() {
        val r = RegrasGravacao(Gatilho.SEGURAR, inicioMs = 1000)
        gravar(r, 1080, 1320) { fala }
        assertEquals(FimGravacao.SOLTOU, r.soltar(1390))
        assertEquals(390, r.duracaoMs(5000))
        assertFalse(r.aproveitar())
        val r2 = RegrasGravacao(Gatilho.SEGURAR, inicioMs = 1000)
        r2.soltar(1400)
        assertTrue(r2.aproveitar())
    }

    @Test
    fun quinzeSegundosSoltaSozinho() {
        val r = RegrasGravacao(Gatilho.SEGURAR, inicioMs = 0)
        // segurando e falando sem parar
        val (fim, t) = gravar(r, 80, 20_000) { fala }
        assertEquals(FimGravacao.LIMITE, fim)
        assertEquals(15_040L, t) // primeiro bloco ≥ 15 s (múltiplo de 80 ms)
        assertTrue(r.aproveitar())
        assertEquals(FimGravacao.LIMITE, r.soltar(15_500)) // soltar depois não muda o fim
    }

    @Test
    fun segurarIgnoraSilencioEAusenciaDeFala() {
        val r = RegrasGravacao(Gatilho.SEGURAR, inicioMs = 0)
        val (fim, _) = gravar(r, 80, 8000) { if (it < 1000) fala else silencio }
        assertNull(fim)
        assertEquals(FimGravacao.SOLTOU, r.soltar(8000))
        assertTrue(r.aproveitar())
    }

    @Test
    fun cincoSegundosSemFalaAposWakeCancela() {
        for (g in listOf(Gatilho.WAKE, Gatilho.BOTAO_BT, Gatilho.VOICE_COMMAND)) {
            val r = RegrasGravacao(g, inicioMs = 10_000)
            val (fim, t) = gravar(r, 10_080, 20_000) { silencio }
            assertEquals(FimGravacao.SEM_FALA, fim)
            assertEquals(15_040L, t)
            assertFalse(r.aproveitar())
        }
    }

    @Test
    fun silencioDe800msDepoisDeFalaEncerra() {
        val r = RegrasGravacao(Gatilho.WAKE, inicioMs = 0)
        // 3 s de silêncio (sem cancelar: < 5 s), fala até 4 s, depois silêncio
        val (fim, t) = gravar(r, 80, 10_000) { if (it in 3000 until 4000) fala else silencio }
        assertEquals(FimGravacao.SILENCIO, fim)
        assertEquals(4000L + 800L, t) // silêncio começa em 4000; 800 ms depois
        assertTrue(r.aproveitar())
    }

    @Test
    fun silencioCurtoNaoEncerra() {
        val vad = VadEnergia()
        assertFalse(vad.alimentar(silencio, 0)) // sem fala ainda
        assertFalse(vad.alimentar(fala, 80))
        assertFalse(vad.alimentar(silencio, 160))
        assertFalse(vad.alimentar(silencio, 880)) // 720 ms
        assertFalse(vad.alimentar(fala, 960)) // voltou a falar: zera
        assertFalse(vad.alimentar(silencio, 1040))
        assertTrue(vad.alimentar(silencio, 1840))
        vad.reiniciar()
        assertFalse(vad.houveFala)
    }

    @Test
    fun canceladoDescarta() {
        val r = RegrasGravacao(Gatilho.WAKE, inicioMs = 0)
        gravar(r, 80, 2000) { fala }
        assertEquals(FimGravacao.CANCELADO, r.cancelar(2000))
        assertFalse(r.aproveitar())
        assertEquals(FimGravacao.CANCELADO, r.bloco(fala, 2080))
    }
}
