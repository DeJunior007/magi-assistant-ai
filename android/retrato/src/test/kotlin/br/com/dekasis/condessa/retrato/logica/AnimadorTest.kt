package br.com.dekasis.condessa.retrato.logica

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.Random

class AnimadorTest {
    private fun fixture(): Map<*, *> {
        var d: File? = File("").absoluteFile
        while (d != null) {
            val f = File(d, "tests/fixtures/retrato/sequencia.json")
            if (f.isFile) return JsonMini.ler(f.readText()) as Map<*, *>
            d = d.parentFile
        }
        error("tests/fixtures/retrato/sequencia.json não achado (rode scripts/retrato_sequencia.py)")
    }

    private fun estado(nome: String) = EstadoRetrato.valueOf(nome.uppercase())

    /** CA-M10: 10 s a 60 Hz com semente fixa = sequência do `scripts/retrato_sequencia.py`. */
    @Test
    fun sequenciaBateComOPython() {
        val fx = fixture()
        val c = fx["constantes"] as Map<*, *>
        assertEquals(listOf(Animador.BLINK_EVERY.first, Animador.BLINK_EVERY.second), c["BLINK_EVERY"])
        assertEquals(Animador.BLINK_LEN, c["BLINK_LEN"] as Double, 0.0)
        assertEquals(Animador.MOUTH_HOLD, c["MOUTH_HOLD"] as Double, 0.0)
        val niveis = c["MOUTH_LEVELS"] as List<*>
        assertEquals(Animador.MOUTH_LEVELS.first, (niveis[0] as Double).toFloat())
        assertEquals(Animador.MOUTH_LEVELS.second, (niveis[1] as Double).toFloat())

        var hora = 12
        val anim = Animador(PortraitToml(fx["toml"] as String), Random((fx["semente"] as Double).toLong())) { hora }
        val quadros = fx["quadros"] as List<*>
        assertEquals(600, quadros.size)
        for ((i, o) in quadros.withIndex()) {
            val e = o as Map<*, *>
            hora = (e["hora"] as Double).toInt()
            val st = estado(e["estado"] as String)
            val q = anim.quadro(st, (e["nivel"] as Double).toFloat(), e["t"] as Double)
            val msg = "quadro $i (${e["estado"]}, t=${e["t"]})"
            assertEquals("$msg olhos", e["olhos"], q.olhos)
            assertEquals("$msg boca", e["boca"], q.boca)
            assertEquals("$msg dy", (e["dy"] as Double).toFloat(), q.dyRespiracao, 1e-4f)
            assertEquals("$msg acordada", e["acordada"], q.acordada)
            assertEquals("$msg fps", (e["fps"] as Double).toInt(), anim.fpsAlvo(st, anim.piscandoAgora))
        }
        assertTrue("a sequência tem de piscar", quadros.any { (it as Map<*, *>)["olhos"] == "B3" })
    }

    /** CA-M11: série sintética de níveis → nenhuma boca dura < 70 ms; limiares exatos. */
    @Test
    fun bocaSegura70msELimiaresExatos() {
        val anim = Animador(PortraitToml(""), Random(7)) { 12 }
        val rng = Random(42)
        val trocas = mutableListOf<Pair<Double, String>>()
        var ant: String? = null
        for (i in 0 until 6000) { // 100 s a 60 Hz, nível pulando ao acaso
            val t = 10.0 + i / 60.0
            val b = anim.quadro(EstadoRetrato.SPEAKING, rng.nextFloat(), t).boca
            if (b != ant) { trocas += t to b; ant = b }
        }
        assertTrue("precisa trocar bastante", trocas.size > 100)
        for (k in 1 until trocas.size) {
            val dur = trocas[k].first - trocas[k - 1].first
            assertTrue("boca ${trocas[k - 1].second} durou ${dur * 1000} ms", dur >= Animador.MOUTH_HOLD - 1e-9)
        }

        fun boca(nivel: Float): String {
            val a = Animador(PortraitToml(""), Random(1)) { 12 }
            return a.quadro(EstadoRetrato.SPEAKING, nivel, 0.0).boca
        }
        assertEquals("C1", boca(0f))
        assertEquals("C1", boca(Math.nextDown(0.18f)))
        assertEquals("C2", boca(0.18f))
        assertEquals("C2", boca(Math.nextDown(0.72f)))
        assertEquals("C3", boca(0.72f))
        assertEquals("C3", boca(2f))
        assertEquals("C1", boca(-1f))
    }

    @Test
    fun piscadaMeioFechadoMeioEDormindoANoite() {
        var hora = 12
        val anim = Animador(PortraitToml(""), Random(3)) { hora }
        val olhos = (0 until 60 * 8).map { anim.quadro(EstadoRetrato.LISTENING, 0f, it / 60.0).olhos }
        val pisca = olhos.indexOfFirst { it != "B1" }
        assertTrue("piscou em 3–6 s", pisca in 3 * 60..6 * 60 + 1)
        val piscada = olhos.drop(pisca).takeWhile { it != "B1" }
        assertTrue("120 ms ≈ 7 quadros: $piscada", piscada.size in 7..8)
        assertEquals(listOf("B2", "B3", "B2"), piscada.fold(listOf<String>()) { a, o -> if (a.lastOrNull() == o) a else a + o })
        hora = 23
        val q = anim.quadro(EstadoRetrato.SLEEPING, 0f, 100.0)
        assertEquals("B15", q.olhos)
        assertEquals(0f, q.dyRespiracao)
        assertEquals(false, q.acordada)
        hora = 7
        assertEquals(true, anim.quadro(EstadoRetrato.SLEEPING, 0f, 100.5).acordada)
    }
}
