package br.com.dekasis.condessa.voz.android

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import kotlin.math.PI
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/** O bip de começo/fim de turno sem as mãos (R2.6). */
fun interface Bipe {
    fun tocar()
}

/**
 * Bip de 120 ms a 880 Hz (spec §5.2). O `ToneGenerator` só toca tons prontos (não escolhe a
 * frequência), por isso o seno sai de um `AudioTrack` estático, gerado uma vez. dono: A3.2.
 */
class Bip(
    private val freqHz: Int = FREQ_HZ,
    private val duracaoMs: Int = DURACAO_MS,
    private val volume: Float = 0.35f,
) : Bipe {
    private var faixa: AudioTrack? = null

    @Synchronized
    override fun tocar() {
        val t = faixa ?: criar().also { faixa = it }
        try {
            if (t.playState == AudioTrack.PLAYSTATE_PLAYING) t.stop()
            t.reloadStaticData()
            t.play()
        } catch (_: IllegalStateException) {
        }
    }

    @Synchronized
    fun liberar() {
        faixa?.release()
        faixa = null
    }

    private fun criar(): AudioTrack {
        val pcm = amostras(freqHz, duracaoMs, TAXA, volume)
        val t = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build(),
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(TAXA)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build(),
            )
            .setTransferMode(AudioTrack.MODE_STATIC)
            .setBufferSizeInBytes(pcm.size * 2)
            .build()
        t.write(pcm, 0, pcm.size)
        return t
    }

    companion object {
        const val FREQ_HZ = 880
        const val DURACAO_MS = 120
        private const val TAXA = 16_000
        private const val RAMPA_MS = 5

        /** Seno PCM16 com rampas de 5 ms nas pontas (sem estalo). Puro. */
        fun amostras(freqHz: Int, duracaoMs: Int, taxa: Int, volume: Float): ShortArray {
            val n = taxa * duracaoMs / 1000
            val rampa = taxa * RAMPA_MS / 1000
            val pico = 32767f * volume.coerceIn(0f, 1f)
            return ShortArray(n) { i ->
                val env = if (rampa == 0) 1f else min(1f, min(i, n - 1 - i).toFloat() / rampa)
                (pico * env * sin(2 * PI * freqHz * i / taxa).toFloat()).roundToInt().toShort()
            }
        }
    }
}
