package br.com.dekasis.condessa.ui.parear

import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.Cofre
import br.com.dekasis.condessa.rede.logica.AvisoSessao
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Lógica do Parear (R6) sobre a `ApiAyanami` real, com um interceptor no lugar da rede (sem
 * `MockWebServer`: o `:app` não tem os testFixtures do `:rede`) e um `Cofre` em memória.
 */
class ControleParearTest {
    private class CofreFalso : Cofre {
        val itens = mutableMapOf<String, String>()
        override fun ler(chave: String) = itens[chave]
        override fun gravar(chave: String, valor: String) {
            itens[chave] = valor
        }
        override fun apagar() = itens.clear()
    }

    private val base = "https://ayanami.exemplo.ts.net"
    private val tokenFalso = "ayn_celular_FALSO0000"
    private val pedidos = mutableListOf<Request>()
    private val cofre = CofreFalso()
    private var nomeGravado: String? = null
    private var pareou = 0

    private fun api(status: Int, corpo: String): ApiAyanami {
        val falsa = Interceptor { cadeia ->
            pedidos += cadeia.request()
            Response.Builder().request(cadeia.request()).protocol(Protocol.HTTP_1_1).code(status).message("x")
                .body(corpo.toResponseBody("application/json".toMediaType())).build()
        }
        return ApiAyanami(cofre, OkHttpClient.Builder().addInterceptor(falsa).build(), io = Dispatchers.Unconfined)
    }

    private fun controle(a: ApiAyanami) = ControleParear(a::trocarCodigo, cofre, { nomeGravado = it }, { pareou++ })

    @Test fun `código errado vira frase, limpa o código e não grava token`() = runBlocking {
        val c = controle(api(400, """{"erro":"codigo_invalido"}"""))
        c.endereco(base)
        c.codigo("123456")
        assertFalse(c.parear())
        assertEquals("Código errado ou expirado.", c.estado.value.erro)
        assertEquals("", c.estado.value.codigo)
        assertFalse(c.estado.value.enviando)
        assertNull(cofre.ler(Cofre.TOKEN))
        assertEquals(0, pareou)
        assertEquals(1, pedidos.size)
    }

    @Test fun `sucesso grava o token e a base no cofre falso e avisa`() = runBlocking {
        val c = controle(api(200, """{"token":"$tokenFalso","nome":"celular-pedro","escopos":["celular"]}"""))
        c.endereco("$base/")
        c.codigo("65 43-21")
        assertTrue(c.parear())
        assertEquals(tokenFalso, cofre.ler(Cofre.TOKEN))
        assertEquals("$base/", cofre.ler(Cofre.BASE))
        assertEquals("celular-pedro", nomeGravado)
        assertEquals(1, pareou)
        assertNull(c.estado.value.erro)
        val p = pedidos.single()
        assertEquals("/v1/pareamento/trocar", p.url.encodedPath)
        assertNull(p.header("Authorization"))
    }

    @Test fun `campos inválidos não chamam a Ayanami`() = runBlocking {
        val c = controle(api(200, "{}"))
        c.endereco("http://ayanami.exemplo.ts.net")
        c.codigo("123456")
        assertFalse(c.parear())
        assertEquals("O endereço começa com https://.", c.estado.value.erro)
        c.endereco(base)
        c.codigo("12a45")
        assertEquals("1245", c.estado.value.codigo)
        assertFalse(c.parear())
        assertEquals("O código tem 6 dígitos.", c.estado.value.erro)
        c.codigo("123456")
        c.nome("  ")
        assertFalse(c.parear())
        assertEquals("Dê um nome ao aparelho.", c.estado.value.erro)
        assertTrue(pedidos.isEmpty())
    }

    @Test fun `host fora do tailnet é recusado pela política`() = runBlocking {
        val c = controle(api(200, "{}"))
        c.endereco("https://exemplo.com")
        c.codigo("123456")
        assertFalse(c.parear())
        assertTrue(c.estado.value.erro!!.startsWith("Endereço da Ayanami recusado"))
        assertTrue(pedidos.isEmpty())
    }

    @Test fun `401 depois de pareado apaga o token e pede Parear`() = runBlocking {
        cofre.gravar(Cofre.BASE, "$base/")
        cofre.gravar(Cofre.TOKEN, tokenFalso)
        val a = api(401, "{}")
        val aviso = async(Dispatchers.Unconfined) { a.avisos.first() }
        runCatching { a.saude() }
        assertNull(cofre.ler(Cofre.TOKEN))
        assertEquals(AvisoSessao.IrParaParear, aviso.await())
    }
}
