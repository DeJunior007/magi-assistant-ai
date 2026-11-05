package br.com.dekasis.condessa.ui.confirma

import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.JsonAyanami
import br.com.dekasis.condessa.ui.gaveta.isoMs
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/** Corpo do SSE `confirma` (Ayanami §1.2 `Confirma`); o `:app` não tem o plugin de serialização. */
data class PedidoConfirma(val pedido: String, val descricao: String = "", val expiraEm: String? = null) {
    companion object {
        fun de(dados: String): PedidoConfirma? = try {
            val o = JsonAyanami.parseToJsonElement(dados).jsonObject
            fun txt(k: String) = o[k]?.jsonPrimitive?.contentOrNull
            txt("pedido")?.takeIf { it.isNotBlank() }?.let { PedidoConfirma(it, txt("descricao").orEmpty(), txt("expira_em")) }
        } catch (_: Exception) {
            null
        }
    }
}

enum class FaseConfirma { AGUARDANDO, ARMADO, ENVIANDO, CONFIRMADO, RECUSADO, EXPIROU, JA_RESPONDIDA }

data class CartaoConfirma(val pedido: String, val descricao: String, val fase: FaseConfirma, val aviso: String? = null)

/**
 * Cartão de confirmação (R3.5): "Confirmar" só no 2º toque em 3 s → `POST /v1/confirma/{pedido}`;
 * `410` ou `expira_em` vencido → "expirou". Nunca aceita sozinho (DS17). dono: A4.3.
 */
class ControleConfirma(private val cliente: ClienteAyanami, private val relogio: () -> Long) {
    private val conhecidos = LinkedHashMap<String, PedidoConfirma>()
    private val duplo = DuploToque(relogio)
    private val _cartao = MutableStateFlow<CartaoConfirma?>(null)
    val cartao: StateFlow<CartaoConfirma?> = _cartao.asStateFlow()

    /** `data:` do SSE `confirma`; devolve o `pedido` (a tela navega) ou `null` se não entendeu. */
    fun receber(dados: String): String? {
        val p = PedidoConfirma.de(dados) ?: return null
        conhecidos[p.pedido] = p
        while (conhecidos.size > 20) conhecidos.remove(conhecidos.keys.first())
        return p.pedido
    }

    /** Rota `confirma/{pedido}` (SSE ou push; do push só vem o id). */
    fun abrir(pedido: String) {
        duplo.limpar()
        val p = conhecidos[pedido]
        val fase = if (p != null && venceu(p)) FaseConfirma.EXPIROU else FaseConfirma.AGUARDANDO
        _cartao.value = CartaoConfirma(pedido, p?.descricao?.ifBlank { null } ?: DESCRICAO_SEM_TEXTO, fase, fraseDe(fase))
    }

    suspend fun tocarConfirmar() {
        val c = _cartao.value ?: return
        if (c.fase != FaseConfirma.AGUARDANDO && c.fase != FaseConfirma.ARMADO) return
        if (conhecidos[c.pedido]?.let(::venceu) == true) return fase(FaseConfirma.EXPIROU)
        if (!duplo.tocar(c.pedido)) return fase(FaseConfirma.ARMADO)
        responder(c, true)
    }

    /** Volta de [FaseConfirma.ARMADO] quando passam os 3 s sem o 2º toque. */
    fun desarmar() {
        val c = _cartao.value ?: return
        if (c.fase == FaseConfirma.ARMADO && !duplo.armado(c.pedido)) fase(FaseConfirma.AGUARDANDO)
    }

    suspend fun recusar() {
        val c = _cartao.value ?: return
        if (c.fase == FaseConfirma.AGUARDANDO || c.fase == FaseConfirma.ARMADO) responder(c, false)
    }

    private suspend fun responder(c: CartaoConfirma, sim: Boolean) {
        fase(FaseConfirma.ENVIANDO)
        try {
            cliente.confirmar(c.pedido, sim)
            fase(if (sim) FaseConfirma.CONFIRMADO else FaseConfirma.RECUSADO)
        } catch (e: CancellationException) {
            throw e
        } catch (e: ErroAyanami.Http) {
            when (e.status) {
                410 -> fase(FaseConfirma.EXPIROU)
                409 -> fase(FaseConfirma.JA_RESPONDIDA)
                else -> fase(FaseConfirma.AGUARDANDO, e.frase)
            }
        } catch (e: ErroAyanami) {
            fase(FaseConfirma.AGUARDANDO, e.frase)
        } catch (_: Exception) {
            fase(FaseConfirma.AGUARDANDO, "Não consegui falar com a Ayanami; tenta de novo.")
        }
    }

    private fun fase(f: FaseConfirma, aviso: String? = fraseDe(f)) {
        _cartao.value = _cartao.value?.copy(fase = f, aviso = aviso)
    }

    private fun venceu(p: PedidoConfirma): Boolean {
        val ms = isoMs(p.expiraEm) ?: return false
        return relogio() > ms
    }

    companion object {
        const val DESCRICAO_SEM_TEXTO = "A Condessa pede a sua confirmação."
        const val TOQUE_DE_NOVO = "Toque de novo em 3 s para confirmar."

        fun fraseDe(f: FaseConfirma): String? = when (f) {
            FaseConfirma.ARMADO -> TOQUE_DE_NOVO
            FaseConfirma.ENVIANDO -> "Enviando…"
            FaseConfirma.CONFIRMADO -> "Confirmado."
            FaseConfirma.RECUSADO -> "Recusado."
            FaseConfirma.EXPIROU -> "expirou"
            FaseConfirma.JA_RESPONDIDA -> "Isso já foi respondido."
            FaseConfirma.AGUARDANDO -> null
        }
    }
}
