package br.com.dekasis.condessa.voz.logica

/**
 * Fim de fala por energia (spec §5.1): depois de ter havido fala (bloco ≥ [limiarDbfs]), [silencioMs]
 * seguidos abaixo do limiar encerram a fala. Relógio injetado.
 */
class VadEnergia(
    val limiarDbfs: Double = LIMIAR_DBFS,
    val silencioMs: Long = SILENCIO_MS,
) {
    /** Já houve ao menos um bloco de fala. */
    var houveFala = false
        private set

    private var silencioDesde: Long? = null

    /** `true` quando a fala terminou (silêncio de [silencioMs] depois de fala). */
    fun alimentar(bloco: ShortArray, agoraMs: Long): Boolean {
        if (Nivel.dbfs(bloco) >= limiarDbfs) {
            houveFala = true
            silencioDesde = null
            return false
        }
        if (!houveFala) return false
        val desde = silencioDesde ?: agoraMs.also { silencioDesde = it }
        return agoraMs - desde >= silencioMs
    }

    fun reiniciar() {
        houveFala = false
        silencioDesde = null
    }

    companion object {
        const val LIMIAR_DBFS = -45.0
        const val SILENCIO_MS = 800L
    }
}
