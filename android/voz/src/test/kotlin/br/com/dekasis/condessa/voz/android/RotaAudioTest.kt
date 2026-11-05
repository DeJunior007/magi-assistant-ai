package br.com.dekasis.condessa.voz.android

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Spec §5.4: quem prende e solta o fone, e os 2 s de espera do SCO. */
class RotaAudioTest {
    private class PlataformaFalsa(
        var fone: RotaAudio.Saida? = RotaAudio.Saida.BLUETOOTH,
        var ligar: suspend () -> Boolean = { true },
    ) : PlataformaRota {
        val chamadas = mutableListOf<String>()
        override fun foneConectado() = fone
        override suspend fun ligarBluetooth(): Boolean {
            chamadas += "ligarBt"
            return ligar()
        }
        override fun soltarBluetooth() { chamadas += "soltarBt" }
        override fun usarAltoFalante() { chamadas += "usarAf" }
        override fun soltarAltoFalante() { chamadas += "soltarAf" }
    }

    @Test
    fun `fone bluetooth prende antes de gravar e solta depois da fala`() = runTest {
        val p = PlataformaFalsa()
        val rota = RotaAudio(p)
        assertEquals(RotaAudio.Saida.BLUETOOTH, rota.ligar())
        assertEquals(listOf("ligarBt"), p.chamadas)
        rota.soltar()
        assertEquals(listOf("ligarBt", "soltarBt"), p.chamadas)
    }

    @Test
    fun `soltar duas vezes so desfaz uma`() = runTest {
        val p = PlataformaFalsa()
        val rota = RotaAudio(p)
        rota.ligar()
        rota.soltar()
        rota.soltar()
        assertEquals(listOf("ligarBt", "soltarBt"), p.chamadas)
    }

    @Test
    fun `barge-in com a rota presa nao refaz o SCO`() = runTest {
        val p = PlataformaFalsa()
        val rota = RotaAudio(p)
        rota.ligar()
        assertEquals(RotaAudio.Saida.BLUETOOTH, rota.ligar())
        assertEquals(listOf("ligarBt"), p.chamadas)
    }

    @Test
    fun `SCO que conecta dentro dos 2 s usa o fone`() = runTest {
        val conectou = CompletableDeferred<Boolean>()
        val rota = RotaAudio(PlataformaFalsa(ligar = { conectou.await() }))
        val saida = async { rota.ligar() }
        advanceTimeBy(RotaAudio.ESPERA_SCO_MS - 1)
        runCurrent()
        assertFalse(saida.isCompleted)
        conectou.complete(true)
        assertEquals(RotaAudio.Saida.BLUETOOTH, saida.await())
    }

    @Test
    fun `SCO sem resposta em 2 s fica no microfone do aparelho e desfaz o pedido`() = runTest {
        val p = PlataformaFalsa(ligar = { awaitCancellation() })
        val rota = RotaAudio(p)
        val saida = async { rota.ligar() }
        advanceTimeBy(RotaAudio.ESPERA_SCO_MS - 1)
        runCurrent()
        assertFalse(saida.isCompleted)
        advanceTimeBy(1)
        runCurrent()
        assertTrue(saida.isCompleted)
        assertEquals(RotaAudio.Saida.ALTO_FALANTE, saida.await())
        assertEquals(listOf("ligarBt", "soltarBt"), p.chamadas)
        rota.soltar()
        assertEquals("nada preso: o soltar não repete", listOf("ligarBt", "soltarBt"), p.chamadas)
    }

    @Test
    fun `sistema que recusa o fone cai no aparelho`() = runTest {
        val p = PlataformaFalsa(ligar = { false })
        assertEquals(RotaAudio.Saida.ALTO_FALANTE, RotaAudio(p).ligar())
        assertEquals(listOf("ligarBt", "soltarBt"), p.chamadas)
    }

    @Test
    fun `turno cancelado durante a espera desfaz o pedido`() = runTest {
        val p = PlataformaFalsa(ligar = { awaitCancellation() })
        val saida = async { RotaAudio(p).ligar() }
        runCurrent()
        saida.cancel()
        runCurrent()
        assertEquals(listOf("ligarBt", "soltarBt"), p.chamadas)
    }

    @Test
    fun `sem fone e fone com fio nao mexem na rota`() = runTest {
        val semFone = PlataformaFalsa(fone = null)
        val rotaSem = RotaAudio(semFone)
        assertEquals(RotaAudio.Saida.ALTO_FALANTE, rotaSem.ligar())
        rotaSem.soltar()
        assertEquals(emptyList<String>(), semFone.chamadas)
        val comFio = PlataformaFalsa(fone = RotaAudio.Saida.FONE)
        val rotaFio = RotaAudio(comFio)
        assertEquals(RotaAudio.Saida.FONE, rotaFio.ligar())
        rotaFio.soltar()
        assertEquals(emptyList<String>(), comFio.chamadas)
    }

    @Test
    fun `ajuste sempre alto-falante ignora o fone conectado`() = runTest {
        val p = PlataformaFalsa()
        val rota = RotaAudio(p).apply { ajuste = AjusteSaida.SEMPRE_ALTO_FALANTE }
        assertEquals(RotaAudio.Saida.ALTO_FALANTE, rota.ligar())
        rota.soltar()
        assertEquals(listOf("usarAf", "soltarAf"), p.chamadas)
    }
}
