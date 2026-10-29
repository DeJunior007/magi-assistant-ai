package br.com.dekasis.condessa.voz.logica

import kotlin.math.log10

/** Nível de blocos PCM16 (porta de `block_dbfs` de `magi/satellite/wake.py`). */
object Nivel {
    /** Silêncio digital. */
    const val SILENCIO_DBFS = -120.0

    /** Amostras por bloco de 80 ms a 16 kHz (spec §5.1). */
    const val AMOSTRAS_BLOCO = 1280

    /** Duração de um bloco de [AMOSTRAS_BLOCO] amostras. */
    const val BLOCO_MS = 80L

    /** Nível RMS de [pcm] em dBFS (silêncio digital = [SILENCIO_DBFS]). */
    fun dbfs(pcm: ShortArray): Double {
        if (pcm.isEmpty()) return SILENCIO_DBFS
        var soma = 0.0
        for (s in pcm) soma += s.toDouble() * s.toDouble()
        val ms = soma / pcm.size / (32768.0 * 32768.0)
        return if (ms > 1e-12) 10.0 * log10(ms) else SILENCIO_DBFS
    }
}
