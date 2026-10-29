package br.com.dekasis.condessa.voz.logica

/**
 * Portão de energia do wake word (spec §5.2, porta do portão de `magi/satellite/wake.py`).
 *
 * Abaixo de [limiarDbfs] o bloco é silêncio e o modelo não roda: o bloco vai para a pré-rolagem
 * (últimos [preRolagem] blocos). Quando o som volta, a pré-rolagem é entregue de uma vez como
 * contexto (o modelo processa sem decidir) e o portão fica aberto por [hangoverMs] depois do
 * último bloco acima do limiar. Relógio injetado (`agoraMs`, monotônico).
 */
class PortaoEnergia(
    val limiarDbfs: Double = LIMIAR_DBFS,
    val preRolagem: Int = PRE_ROLAGEM_BLOCOS,
    val hangoverMs: Long = HANGOVER_MS,
) {
    /** O que o detector deve receber: [contexto] (pré-rolagem concatenada, sem decidir) e o [bloco]. */
    class Passagem(val contexto: ShortArray?, val bloco: ShortArray)

    private val guardados = ArrayDeque<ShortArray>()
    private var abertoAte = Long.MIN_VALUE

    /** Blocos barrados (diagnóstico). */
    var pulados = 0
        private set

    /** `null` = portão fechado (bloco guardado na pré-rolagem); senão, o que passa ao modelo. */
    fun passar(bloco: ShortArray, agoraMs: Long): Passagem? {
        if (Nivel.dbfs(bloco) >= limiarDbfs) {
            var contexto: ShortArray? = null
            if (agoraMs >= abertoAte && guardados.isNotEmpty()) {
                contexto = concatenar(guardados)
                guardados.clear()
            }
            abertoAte = agoraMs + hangoverMs
            return Passagem(contexto, bloco)
        }
        if (agoraMs < abertoAte) return Passagem(null, bloco)
        guardados.addLast(bloco)
        while (guardados.size > preRolagem) guardados.removeFirst()
        pulados++
        return null
    }

    fun reiniciar() {
        guardados.clear()
        abertoAte = Long.MIN_VALUE
    }

    private fun concatenar(blocos: Collection<ShortArray>): ShortArray {
        val saida = ShortArray(blocos.sumOf { it.size })
        var i = 0
        for (b in blocos) {
            b.copyInto(saida, i)
            i += b.size
        }
        return saida
    }

    companion object {
        const val LIMIAR_DBFS = -50.0
        const val PRE_ROLAGEM_BLOCOS = 16
        const val HANGOVER_MS = 2000L
    }
}
