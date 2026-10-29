package br.com.dekasis.condessa.rede

import br.com.dekasis.condessa.rede.logica.EventoSse
import br.com.dekasis.condessa.rede.logica.ParserSse
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** CA-M17 (parte do parser). */
class ParserSseTest {
    @Test fun `CA-M17 event id e data multilinha`() {
        val p = ParserSse()
        val evs = p.alimentar("event: turno.texto\nid: 41\ndata: linha 1\ndata: linha 2\n\n")
        assertEquals(listOf(EventoSse("turno.texto", "41", "linha 1\nlinha 2")), evs)
        assertEquals("41", p.ultimoId)
    }

    @Test fun `CA-M17 comentarios ignorados e nome padrao message`() {
        val p = ParserSse()
        val evs = p.alimentar(": ping\n\n:outro\ndata:{\"a\":1}\n\n")
        assertEquals(listOf(EventoSse("message", null, "{\"a\":1}")), evs)
    }

    @Test fun `CA-M17 retry so com digitos`() {
        val p = ParserSse()
        p.alimentar("retry: 5000\n\n")
        assertEquals(5000L, p.retryMs)
        p.alimentar("retry: 7x\n\n")
        assertEquals(5000L, p.retryMs)
    }

    @Test fun `bloco sem data nao vira evento mas o id persiste`() {
        val p = ParserSse()
        assertEquals(emptyList<EventoSse>(), p.alimentar("id: 9\nevent: x\n\n"))
        assertEquals("9", p.ultimoId)
        val evs = p.alimentar("data: oi\n\n")
        assertEquals(listOf(EventoSse("message", null, "oi")), evs)
        assertEquals("9", p.ultimoId)
    }

    @Test fun `terminadores CRLF e CR e pedacos partidos`() {
        val p = ParserSse()
        assertEquals(emptyList<EventoSse>(), p.alimentar("event: estado\r\ndata: a"))
        assertEquals(emptyList<EventoSse>(), p.alimentar("b\r"))
        val evs = p.alimentar("\n\r\ndata: c\r\r\n")
        assertEquals(listOf(EventoSse("estado", null, "ab"), EventoSse("message", null, "c")), evs)
    }

    @Test fun `campo sem dois pontos espaco unico e campo desconhecido`() {
        val p = ParserSse()
        assertNull(p.linha("data"))
        assertNull(p.linha("data:  dois"))
        assertNull(p.linha("foo: bar"))
        assertEquals(EventoSse("message", null, "\n dois"), p.linha(""))
    }

    @Test fun `reiniciar descarta bloco incompleto`() {
        val p = ParserSse()
        p.alimentar("event: x\ndata: meio")
        p.reiniciar()
        assertEquals(listOf(EventoSse("message", null, "z")), p.alimentar("data: z\n\n"))
    }
}
