package br.com.dekasis.condessa.voz.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.File
import java.nio.file.Files

/** Redes falsas: o mel devolve 8 quadros com o valor da última amostra; a nota = média do último embedding. */
private class RedesFalsas : RedesWake {
    val audios = mutableListOf<FloatArray>()
    val janelas = mutableListOf<Array<FloatArray>>()
    val caracteristicas = mutableListOf<Array<FloatArray>>()

    override fun mel(audio: FloatArray): Array<FloatArray> {
        audios += audio
        return Array(8) { FloatArray(32) { audio.last() } }
    }

    override fun embedding(janela: Array<FloatArray>): FloatArray {
        janelas += janela
        return FloatArray(96) { janela.last()[0] / 100f }
    }

    override fun nota(caracteristicas: Array<FloatArray>): Float {
        this.caracteristicas += caracteristicas
        return caracteristicas.last()[0]
    }
}

class JanelaWakeTest {
    private fun bloco(v: Int, n: Int = 1280) = ShortArray(n) { v.toShort() }

    @Test
    fun `um embedding por 1280 amostras, mel com 480 de contexto e x10+2`() {
        val r = RedesFalsas()
        val j = JanelaWake(r)
        j.processar(bloco(10))
        j.processar(bloco(20))
        assertEquals(2, r.audios.size)
        assertEquals(1760, r.audios[1].size)
        assertEquals(10f, r.audios[1][0]) // contexto = fim do bloco anterior
        assertEquals(20f, r.audios[1][480])
        val janela = r.janelas[1]
        assertEquals(76, janela.size)
        assertEquals(1f, janela[0][0]) // buffer começa com 1
        assertEquals(20f / 10f + 2f, janela.last()[0])
        assertEquals(16, r.caracteristicas[1].size)
    }

    @Test
    fun `os 5 primeiros pedacos valem 0 e resto espera o proximo bloco`() {
        val r = RedesFalsas()
        val j = JanelaWake(r)
        repeat(5) { assertEquals(0f, j.processar(bloco(100)), 0f) }
        assertEquals(0.12f, j.processar(bloco(100)), 1e-6f) // (100/10+2)/100
        // pré-rolagem: 16 blocos de uma vez + meio bloco
        j.reiniciar()
        r.audios.clear()
        j.processar(bloco(100, 1280 * 16 + 640))
        assertEquals(16, r.audios.size)
        j.processar(bloco(100, 640))
        assertEquals(17, r.audios.size)
        assertEquals(0f, r.audios[0][0]) // contexto zerado no reiniciar
    }

    @Test
    fun `abrir sem os tres modelos devolve null`() {
        val dir = Files.createTempDirectory("modelos").toFile()
        File(dir, WakeWordOnnx.MEL).writeText("x")
        File(dir, WakeWordOnnx.EMBEDDING).writeText("x")
        assertNull(WakeWordOnnx.abrir(dir))
        dir.deleteRecursively()
    }
}
