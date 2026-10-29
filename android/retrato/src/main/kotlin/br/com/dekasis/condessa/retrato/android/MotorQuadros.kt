package br.com.dekasis.condessa.retrato.android

import br.com.dekasis.condessa.retrato.logica.Cadencia
import br.com.dekasis.condessa.retrato.logica.EstadoRetrato
import br.com.dekasis.condessa.retrato.logica.Quadro

/**
 * Ponte entre o `withFrameNanos` do [Pintor] e a [Cadencia]: converte o relógio do Choreographer
 * (ns) em segundos e só chama [invalidar] quando há quadro novo (spec §4.3: "quadro igual ao anterior
 * não invalida"). Sem Android — o teste usa um vsync falso. [invalidacoes] conta as escritas.
 * dono: A2.2.
 */
class MotorQuadros(private val cadencia: Cadencia, private val invalidar: (Quadro) -> Unit) {
    var invalidacoes: Long = 0
        private set

    /** Um vsync em [nanos]; devolve `true` se escreveu quadro novo. */
    fun aoQuadro(nanos: Long, estado: EstadoRetrato, nivel: Float): Boolean {
        val q = cadencia.passo(estado, nivel, nanos / 1e9) ?: return false
        invalidacoes++
        invalidar(q)
        return true
    }
}
