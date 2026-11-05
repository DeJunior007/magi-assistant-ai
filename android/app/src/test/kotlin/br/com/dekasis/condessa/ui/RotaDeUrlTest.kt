package br.com.dekasis.condessa.ui

import org.junit.Assert.assertEquals
import org.junit.Test

/** CA-M9: as 3 URLs do push + desconhecida → `telaA`. */
class RotaDeUrlTest {
    @Test fun confirma() = assertEquals("confirma/01JABCDEF0123456789XYZWXYZ", RotaDeUrl.de("/app/#/confirma/01JABCDEF0123456789XYZWXYZ"))

    @Test fun tarefa() = assertEquals("tarefas/7d1c0a52-1b2c-4d5e-9f00-112233445566", RotaDeUrl.de("/app/#/tarefas/7d1c0a52-1b2c-4d5e-9f00-112233445566"))

    @Test fun noticias() {
        assertEquals(Rotas.NOTICIAS, RotaDeUrl.de("#/noticias"))
        assertEquals(Rotas.NOTICIAS, RotaDeUrl.de("/app/#/feed")) // o que `ayanami/push.py` manda
    }

    @Test fun urlInteira() = assertEquals("confirma/abc", RotaDeUrl.de("https://ayanami.exemplo.ts.net/app/#/confirma/abc"))

    @Test fun desconhecidaVaiParaTelaA() {
        listOf(null, "", "/app/", "/app/#/ajustes", "#/confirma/", "#/confirma/a/b", "#/tarefas/../x", "#/confirma/a%2Fb", "javascript:x")
            .forEach { assertEquals(it, Rotas.TELA_A, RotaDeUrl.de(it)) }
    }
}
