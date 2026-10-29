package br.com.dekasis.condessa.voz.android

import br.com.dekasis.condessa.voz.logica.DetectorWake
import br.com.dekasis.condessa.voz.logica.Gatilho
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Microfone falso: conta aberturas; cada leitura "dura" 80 ms do relógio virtual. */
private class MicrofoneFalso(var amostra: () -> Short = { 0 }) : Microfone {
    var aberturas = 0
    var aberto = false
    var eco = false
    var lidos = 0

    override fun abrir(): Boolean {
        aberturas++
        aberto = true
        return true
    }

    override suspend fun ler(destino: ShortArray): Int {
        check(aberto) { "leu com o microfone fechado" }
        delay(80)
        val v = amostra()
        destino.fill(v)
        lidos++
        return destino.size
    }

    override fun eco(ligado: Boolean) {
        eco = ligado
    }

    override fun fechar() {
        aberto = false
    }
}

private class CodificadorFalso : CodificadorTurno {
    val blocos = mutableListOf<ShortArray>()
    var descartado = false

    override fun alimentar(pcm: ShortArray): Boolean {
        blocos += pcm
        return true
    }

    override fun fechar(): ByteArray = byteArrayOf(0x4F, blocos.size.toByte())

    override fun descartar() {
        descartado = true
    }
}

private class SaidaFalsa : SaidaFala {
    override val nivel: StateFlow<Float> = MutableStateFlow(0f)
    var ouvinte: SaidaFala.Ouvinte? = null
    var paradas = 0

    override fun tocar(url: String, cabecalhos: Map<String, String>, ouvinte: SaidaFala.Ouvinte) {
        this.ouvinte = ouvinte
    }

    override fun parar() {
        paradas++
    }
}

/** Nota 1 para som alto (> 1000), 0 para o resto. */
private class DetectorFalso : DetectorWake {
    override fun processar(bloco: ShortArray): Float = if (bloco.last() > 1000) 1f else 0f

    override fun reiniciar() {}
}

@OptIn(ExperimentalCoroutinesApi::class)
class PipelineVozRealTest {
    private val mic = MicrofoneFalso()
    private val saida = SaidaFalsa()
    private var bips = 0
    private val codificadores = mutableListOf<CodificadorFalso>()
    private val eventos = mutableListOf<EventoVoz>()

    private fun TestScope.pipeline(comModelos: Boolean = true): PipelineVozReal {
        val p = PipelineVozReal(
            microfone = mic,
            saida = saida,
            bip = { bips++ },
            novoCodificador = { CodificadorFalso().also { codificadores += it } },
            detector = { if (comModelos) DetectorFalso() else null },
            escopo = backgroundScope,
            io = kotlin.coroutines.EmptyCoroutineContext,
            relogio = { testScheduler.currentTime },
        )
        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) { p.eventos.collect { eventos += it } }
        return p
    }

    @Test
    fun `fala, soltar, cancelar e escuta desligada nao abrem o microfone`() = runTest {
        val p = pipeline()
        p.tocar("https://ayanami.exemplo.ts.net/v1/turno/t1/audio", mapOf("Authorization" to "Bearer falso"))
        saida.ouvinte!!.comecou()
        saida.ouvinte!!.acabou()
        p.pararFala()
        p.soltar()
        p.cancelar()
        p.ligarEscuta(false)
        testScheduler.advanceTimeBy(5_000)
        runCurrent()
        assertEquals(0, mic.aberturas)
        assertEquals(listOf(EventoVoz.AudioComecou, EventoVoz.AudioAcabou), eventos)
    }

    @Test
    fun `segurar abre so durante a gravacao e devolve o ogg`() = runTest {
        val p = pipeline()
        mic.amostra = { 8000 }
        val r = async { p.gravarTurno(Gatilho.SEGURAR, RotaAudio.Saida.ALTO_FALANTE) }
        testScheduler.advanceTimeBy(1_000)
        runCurrent()
        assertTrue(mic.aberto)
        p.soltar()
        runCurrent()
        val ogg = r.await()
        testScheduler.advanceTimeBy(200)
        runCurrent()
        assertArrayEquals(byteArrayOf(0x4F, 12), ogg)
        assertEquals(1, mic.aberturas)
        assertFalse(mic.aberto)
        assertEquals(0, bips)
    }

    @Test
    fun `menos de 400 ms descarta`() = runTest {
        val p = pipeline()
        val r = async { p.gravarTurno(Gatilho.SEGURAR, RotaAudio.Saida.ALTO_FALANTE) }
        testScheduler.advanceTimeBy(300)
        runCurrent()
        p.soltar()
        runCurrent()
        assertNull(r.await())
        assertTrue(codificadores.single().descartado)
        testScheduler.advanceTimeBy(200)
        runCurrent()
        assertFalse(mic.aberto)
    }

    @Test
    fun `sem modelos a escuta nao abre o microfone`() = runTest {
        val p = pipeline(comModelos = false)
        p.ligarEscuta(true)
        testScheduler.advanceTimeBy(1_000)
        runCurrent()
        assertTrue(p.semModelos)
        assertEquals(0, mic.aberturas)
    }

    @Test
    fun `wake abre, dispara com bip e a gravacao leva os blocos desde o disparo`() = runTest {
        val p = pipeline()
        var n = 0
        // 5 blocos de silêncio, 3 altos (o wake), 4 de fala, depois silêncio
        mic.amostra = { n++.let { if (it in 5..11) 8000 else 0 } }
        p.ligarEscuta(true)
        testScheduler.advanceTimeBy(8 * 80 + 1)
        runCurrent()
        assertTrue(mic.aberto)
        assertEquals(listOf<EventoVoz>(EventoVoz.WakeDetectado), eventos)
        assertEquals(1, bips)
        testScheduler.advanceTimeBy(2 * 80)
        runCurrent()
        val r = async { p.gravarTurno(Gatilho.WAKE, RotaAudio.Saida.ALTO_FALANTE) }
        testScheduler.advanceTimeBy(2_000)
        runCurrent()
        val ogg = r.await()
        assertTrue(ogg != null)
        assertTrue(codificadores.single().blocos.first()[0].toInt() == 8000) // fila desde o disparo
        assertEquals(EventoVoz.FimDeFala, eventos.last())
        assertEquals(2, bips) // começo (wake) e fim
        assertTrue(mic.aberto) // escuta segue ligada
        assertEquals(1, mic.aberturas)
        p.ligarEscuta(false)
        testScheduler.advanceTimeBy(200)
        runCurrent()
        assertFalse(mic.aberto)
    }

    @Test
    fun `botao BT sem fala cancela em 5 s e fecha o microfone`() = runTest {
        val p = pipeline()
        val r = async { p.gravarTurno(Gatilho.BOTAO_BT, RotaAudio.Saida.BLUETOOTH) }
        testScheduler.advanceTimeBy(5_200)
        runCurrent()
        assertNull(r.await())
        assertEquals(EventoVoz.Cancelado, eventos.last())
        assertEquals(2, bips)
        testScheduler.advanceTimeBy(200)
        runCurrent()
        assertFalse(mic.aberto)
        assertEquals(1, mic.aberturas)
    }

    @Test
    fun `falando sobe o limiar e liga o eco`() = runTest {
        val p = pipeline()
        p.ligarEscuta(true)
        testScheduler.advanceTimeBy(100)
        runCurrent()
        p.tocar("https://ayanami.exemplo.ts.net/v1/turno/t1/audio", emptyMap())
        saida.ouvinte!!.comecou()
        assertTrue(mic.eco)
        p.pararFala()
        assertFalse(mic.eco)
        assertEquals(1, saida.paradas)
    }
}
