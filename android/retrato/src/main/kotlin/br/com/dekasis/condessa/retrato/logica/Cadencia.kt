package br.com.dekasis.condessa.retrato.logica

/**
 * Decide, a cada `withFrameNanos`, se há quadro novo para pintar (spec §4.3, fps): só calcula no
 * ritmo do [Animador.fpsAlvo] (60/30/8) e só devolve o [Quadro] se mudou — quadro igual ao
 * anterior não invalida (como o `_key` do HUD). Puro; o `Pintor` (A2.2) chama com o relógio
 * do Choreographer em segundos. dono: A2.1.
 */
class Cadencia(private val animador: Animador) {
    private var ultimoEm = Double.NEGATIVE_INFINITY

    /** Último quadro devolvido (o que está na tela). */
    var atual: Quadro? = null
        private set

    /** Quadro novo para invalidar o desenho, ou `null` (cedo demais ou igual ao anterior). */
    fun passo(estado: EstadoRetrato, nivel: Float, agoraS: Double): Quadro? {
        val alvo = animador.fpsAlvo(estado, animador.piscandoAgora)
        if (agoraS - ultimoEm < 1.0 / alvo - 1e-6) return null
        ultimoEm = agoraS
        val q = animador.quadro(estado, nivel, agoraS)
        if (q == atual) return null
        atual = q
        return q
    }
}
