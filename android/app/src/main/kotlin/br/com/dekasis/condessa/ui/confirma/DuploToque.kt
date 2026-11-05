package br.com.dekasis.condessa.ui.confirma

/**
 * Ação perigosa só no 2º toque dentro de [janelaMs] (R3.5, R4.2; desligar a TV e "Confirmar").
 * Puro, relógio injetado. dono: A4.3.
 */
class DuploToque(private val relogio: () -> Long, private val janelaMs: Long = 3_000) {
    private var chave: String? = null
    private var em = 0L

    /** `true` = 2º toque da mesma [chave] na janela (e desarma); `false` = armou. */
    fun tocar(chave: String): Boolean {
        val agora = relogio()
        if (armado(chave, agora)) {
            limpar()
            return true
        }
        this.chave = chave
        em = agora
        return false
    }

    fun armado(chave: String, agora: Long = relogio()): Boolean = this.chave == chave && agora - em <= janelaMs

    fun limpar() {
        chave = null
    }
}
