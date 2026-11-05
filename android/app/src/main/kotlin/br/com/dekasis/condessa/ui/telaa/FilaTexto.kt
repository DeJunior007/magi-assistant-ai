package br.com.dekasis.condessa.ui.telaa

/**
 * Fila local de textos sem conexão (R9.3, spec §3.3): até 5, cada um vale 10 min, saem em ordem. Só em
 * memória (some com o processo, o que o prazo de 10 min já quase cobre). dono: A4.2.
 */
class FilaTexto(
    private val relogio: () -> Long,
    private val maximo: Int = MAXIMO,
    private val validadeMs: Long = VALIDADE_MS,
) {
    private class Item(val texto: String, val entrouMs: Long)

    private val itens = ArrayDeque<Item>()

    /** `false` = fila cheia, o texto não entrou. */
    fun adicionar(texto: String): Boolean {
        expirar()
        if (itens.size >= maximo) return false
        itens.addLast(Item(texto, relogio()))
        return true
    }

    /** O próximo a sair, sem tirar. */
    fun primeiro(): String? {
        expirar()
        return itens.firstOrNull()?.texto
    }

    fun removerPrimeiro() {
        itens.removeFirstOrNull()
    }

    fun pendentes(): List<String> {
        expirar()
        return itens.map { it.texto }
    }

    private fun expirar() {
        val agora = relogio()
        itens.removeAll { agora - it.entrouMs > validadeMs }
    }

    companion object {
        const val MAXIMO = 5
        const val VALIDADE_MS = 10 * 60 * 1000L
    }
}
