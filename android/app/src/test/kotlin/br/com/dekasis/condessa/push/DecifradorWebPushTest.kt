package br.com.dekasis.condessa.push

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test
import java.security.SecureRandom

/** CA-M20: vetores de `scripts/gerar_vetor_webpush.py` (RFC 8291 §5 e `pywebpush`, chaves falsas fixas). */
class DecifradorWebPushTest {

    private fun vetor(nome: String): Map<String, String> {
        val texto = javaClass.classLoader!!.getResource("webpush/$nome")!!.readText()
        return Json.parseToJsonElement(texto).jsonObject.mapValues { it.value.jsonPrimitive.content }
    }

    private fun chaves(v: Map<String, String>, auth: String = v.getValue("auth")) =
        ChavesPush(deb64(v.getValue("ua_privada")), deb64(v.getValue("ua_publica")), deb64(auth))

    @Test
    fun `decifra o exemplo do RFC 8291`() {
        val v = vetor("rfc8291.json")
        val claro = DecifradorWebPush(chaves(v)).decifrar(deb64(v.getValue("corpo")))
        assertEquals(v["texto"], claro?.decodeToString())
    }

    @Test
    fun `decifra a mensagem do pywebpush e le o payload`() {
        val v = vetor("pywebpush.json")
        val claro = DecifradorWebPush(chaves(v)).decifrar(deb64(v.getValue("corpo")))
        assertEquals(v["texto"], claro?.decodeToString())
        val aviso = PayloadAyanami.ler(claro!!)!!
        assertEquals(Canal.TAREFA, aviso.canal)
        assertEquals("Pesquisa pronta", aviso.titulo)
    }

    @Test
    fun `auth errado falha sem excecao`() {
        val v = vetor("rfc8291.json")
        val errado = b64(ByteArray(16) { 7 })
        assertNull(DecifradorWebPush(chaves(v, errado)).decifrar(deb64(v.getValue("corpo"))))
    }

    @Test
    fun `corpo truncado ou adulterado da null`() {
        val v = vetor("rfc8291.json")
        val corpo = deb64(v.getValue("corpo"))
        val d = DecifradorWebPush(chaves(v))
        assertNull(d.decifrar(corpo.copyOf(30)))
        assertNull(d.decifrar(ByteArray(0)))
        assertNull(d.decifrar(corpo.copyOf().also { it[it.size - 1] = (it[it.size - 1] + 1).toByte() }))
    }

    @Test
    fun `chaves geradas tem o formato do PushSubscription e voltam do cofre`() {
        val c = ChavesPush.gerar(SecureRandom())
        assertEquals(65, c.publica.size)
        assertEquals(4.toByte(), c.publica[0])
        assertEquals(16, c.auth.size)
        val lidas = ChavesPush.ler(c.serializar())
        assertNotNull(lidas)
        lidas!!
        assertArrayEquals(c.privada, lidas.privada)
        assertArrayEquals(c.publica, lidas.publica)
        assertEquals(c.authB64, lidas.authB64)
        assertNull(ChavesPush.ler("lixo"))
        assertNull(ChavesPush.ler(null))
    }
}
