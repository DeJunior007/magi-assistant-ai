package br.com.dekasis.condessa.retrato.logica

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class PortraitTomlManifestoTest {
    @Test
    fun tomlSubconjunto() {
        val t = PortraitToml(
            """
            # comentário
            breath_px = 3   # px
            breath_period = 5.0
            renderer = "gl"
            [states]
            idle = { eyes = "B1", mouth = "C1" }
            [states.thinking]
            eyes = "B13" # pensando
            mouth = 'C7'
            blink = ["B2", "B3"]
            [speech]
            mouths = ["C1", "C2"]
            [speech.shapes]
            low = ["C4"]
            [gaze.esq]
            eyes = "B5"
            """.trimIndent(),
        )
        assertEquals(3.0, t.breathPx, 0.0)
        assertEquals(5.0, t.breathPeriod, 0.0)
        assertEquals(EstadoToml("B13", "C7", listOf("B2", "B3")), t.estado("thinking"))
        assertEquals("B1", t.estado("idle").olhos)
        assertEquals(listOf("C1", "C2"), t.bocasFala)
        assertNull(t.estado("speaking").olhos)
        val vazio = PortraitToml("")
        assertEquals(2.0, vazio.breathPx, 0.0)
        assertEquals(4.5, vazio.breathPeriod, 0.0)
        assertEquals(listOf("C1", "C2", "C3"), vazio.bocasFala)
    }

    private val exemplo = """
        {"v":1,"versao":"abc123","lado":768,"base":1024,
         "camadas":[{"id":"fundo_busto","arq":"camadas/fundo_busto.webp","x":0,"y":0,"w":768,"h":768,"grupo":"busto"},
                    {"id":"cabeca","arq":"camadas/cabeca.webp","x":0,"y":0,"w":768,"h":768,"grupo":"busto"},
                    {"id":"olhos","grupo":"busto"},{"id":"boca","grupo":"busto"},
                    {"id":"frente","arq":"camadas/frente.webp","x":0,"y":0,"w":768,"h":768,"grupo":"busto"}],
         "olhos":{"B1":{"arq":"olhos/B1.webp","x":301,"y":288,"w":170,"h":60}},
         "bocas":{"C1":{"arq":"bocas/C1.webp","x":350,"y":402,"w":70,"h":38}},
         "sha256":{"camadas/cabeca.webp":"00ff","olhos/B1.webp":"ab"}}
    """.trimIndent()

    @Test
    fun manifestoExemplo() {
        val m = Manifesto.ler(exemplo)
        assertEquals("abc123", m.versao)
        assertEquals(768, m.lado)
        assertEquals(listOf("fundo_busto", "cabeca", "olhos", "boca", "frente"), m.camadas.map { it.id })
        assertNull(m.camadas[2].arq)
        assertEquals(Recorte("olhos/B1.webp", 301, 288, 170, 60), m.olhos["B1"])
        assertEquals(Recorte("bocas/C1.webp", 350, 402, 70, 38), m.bocas["C1"])
        assertEquals(mapOf("camadas/cabeca.webp" to "00ff", "olhos/B1.webp" to "ab"), m.arquivos)
    }

    @Test
    fun manifestoRecusaCaminhoInseguroEVersao() {
        for (ruim in listOf("../x.webp", "/etc/x", "a/../../b", "a\\b", "a//b", "C:x")) {
            assertThrows(ruim, IllegalArgumentException::class.java) {
                Manifesto.ler(exemplo.replace("olhos/B1.webp\",\"x\"", "$ruim\",\"x\"".replace("\\", "\\\\")))
            }
        }
        assertThrows(IllegalArgumentException::class.java) { Manifesto.ler(exemplo.replace("\"v\":1", "\"v\":2")) }
        assertThrows(IllegalArgumentException::class.java) { Manifesto.ler("{\"v\":1") }
    }
}
