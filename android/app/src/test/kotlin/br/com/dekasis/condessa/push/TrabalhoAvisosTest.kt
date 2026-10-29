package br.com.dekasis.condessa.push

import androidx.work.NetworkType
import org.junit.Assert.assertEquals
import org.junit.Test
import java.util.concurrent.TimeUnit

/** CA-M22 (parte JVM): o pedido real do WorkManager tem 30 min e exige rede conectada. */
class TrabalhoAvisosTest {
    @Test
    fun `pedido periodico de 30 min com rede`() {
        val p = TrabalhoAvisos.pedido(RecaidaAvisos.PERIODO_MIN, exigeRede = true)
        assertEquals(TimeUnit.MINUTES.toMillis(30), p.workSpec.intervalDuration)
        assertEquals(NetworkType.CONNECTED, p.workSpec.constraints.requiredNetworkType)
        assertEquals(TrabalhoAvisos::class.java.name, p.workSpec.workerClassName)
    }
}
