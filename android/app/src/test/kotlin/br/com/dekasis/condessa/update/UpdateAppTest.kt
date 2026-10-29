package br.com.dekasis.condessa.update

import br.com.dekasis.condessa.rede.android.Atualizador
import br.com.dekasis.condessa.rede.android.EstadoUpdate
import br.com.dekasis.condessa.rede.logica.VersaoApp
import java.io.File
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

private val V = VersaoApp(8, "0.8.0", "a".repeat(64), 10, 1, "", "2026-10-29T10:00:00Z", "b".repeat(64))

private class AtualizadorFalso(private val e: EstadoUpdate) : Atualizador {
    val chamadas = mutableListOf<String>()
    override suspend fun verificar() = e.also { chamadas += "verificar" }
    override suspend fun baixarEConferir(v: VersaoApp) = File("condessa-${v.versionCode}.apk").also { chamadas += "baixar" }
    override suspend fun instalar(apk: File) { chamadas += "instalar:${apk.name}" }
}

/** Ciclo do `TrabalhoVersao` e permissão de instalar (spec §7), sem Android. */
class UpdateAppTest {
    @Test fun `nada publicado nao baixa`() = runTest {
        val a = AtualizadorFalso(EstadoUpdate.Nada)
        assertEquals(EstadoUpdate.Nada, UpdateApp.ciclo(a) { true })
        assertEquals(listOf("verificar"), a.chamadas)
        assertEquals(EstadoUpdate.Nada, UpdateApp.estado.value)
    }

    @Test fun `disponivel com permissao baixa e instala`() = runTest {
        val a = AtualizadorFalso(EstadoUpdate.Disponivel(V))
        UpdateApp.ciclo(a) { true }
        assertEquals(listOf("verificar", "baixar", "instalar:condessa-8.apk"), a.chamadas)
    }

    @Test fun `sem permissao baixa mas nao instala e publica o estado`() = runTest {
        val a = AtualizadorFalso(EstadoUpdate.Obrigatoria(V))
        UpdateApp.ciclo(a) { false }
        assertEquals(listOf("verificar", "baixar"), a.chamadas)
        assertEquals(EstadoUpdate.Obrigatoria(V), UpdateApp.estado.value)
    }

    @Test fun `permissao pede uma vez e depois vira faixa`() {
        assertEquals(EstadoPermissao.PODE, PermissaoInstalar.estado(pode = true, jaPediu = true))
        assertEquals(EstadoPermissao.PEDIR, PermissaoInstalar.estado(pode = false, jaPediu = false))
        assertEquals(EstadoPermissao.RECUSADA, PermissaoInstalar.estado(pode = false, jaPediu = true))
    }

    @Test fun `cert em hex minusculo de 64`() {
        val h = PlataformaPm.certSha256(byteArrayOf(1, 2, 3))
        assertEquals("039058c6f2c0cb492c533b0a4d14ef77cc0f78abccced5287d84a1a2011cfb81", h)
    }
}
