package br.com.dekasis.condessa.voz.android

import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.BaseAudioProcessor
import androidx.media3.common.util.UnstableApi
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.log10
import kotlin.math.sqrt

/**
 * Nível da boca (design §3.1): passa o PCM adiante sem mudar (como o `TeeAudioProcessor`), mede o
 * RMS a cada [blocoMs] e normaliza em dB entre o piso [pisoDbfs] (→ 0) e o pico móvel de
 * [janelaPicoMs] (→ 1). Cada nível leva o carimbo do *presentation time* do bloco (amostras desde o
 * `flush`, a partir de 0 — um item progressivo, sem busca). O atraso de saída sai de [nivelEm]: o
 * [Tocador] pergunta pela posição do player, que o ExoPlayer já corrige com `AudioTrack.getTimestamp`
 * (no BT A2DP ≈ 150–250 ms) — a boca anda com o som que sai do fone. dono: A3.2.
 */
@OptIn(UnstableApi::class)
class AmplitudeProcessor(
    private val pisoDbfs: Double = PISO_DBFS,
    private val janelaPicoMs: Int = JANELA_PICO_MS,
    private val blocoMs: Int = BLOCO_MS,
) : BaseAudioProcessor() {
    private class Medida(val ptsUs: Long, val nivel: Float)

    private val fila = ArrayDeque<Medida>()
    private val picos = ArrayDeque<Double>()
    private var quadrosBloco = 0
    private var canais = 1
    private var taxa = 0
    private var acumulado = 0.0
    private var nAcumulado = 0
    private var quadrosVistos = 0L
    private var ultimo = 0f

    /** Nível do som que sai agora ([posicaoUs] = posição do player); descarta os blocos já passados. */
    fun nivelEm(posicaoUs: Long): Float = synchronized(fila) {
        while (fila.isNotEmpty() && fila.first().ptsUs <= posicaoUs) ultimo = fila.removeFirst().nivel
        ultimo
    }

    override fun onConfigure(inputAudioFormat: AudioProcessor.AudioFormat): AudioProcessor.AudioFormat {
        if (inputAudioFormat.encoding != C.ENCODING_PCM_16BIT) {
            throw AudioProcessor.UnhandledAudioFormatException(inputAudioFormat)
        }
        return inputAudioFormat
    }

    override fun queueInput(inputBuffer: ByteBuffer) {
        val n = inputBuffer.remaining()
        if (n == 0) return
        medir(inputBuffer.duplicate().order(ByteOrder.LITTLE_ENDIAN))
        replaceOutputBuffer(n).put(inputBuffer).flip()
    }

    private fun medir(b: ByteBuffer) {
        if (taxa == 0) {
            taxa = inputAudioFormat.sampleRate
            canais = inputAudioFormat.channelCount.coerceAtLeast(1)
            quadrosBloco = (taxa * blocoMs / 1000).coerceAtLeast(1)
        }
        while (b.remaining() >= 2 * canais) {
            var soma = 0.0
            repeat(canais) {
                val x = b.short / 32768.0
                soma += x * x
            }
            acumulado += soma / canais
            nAcumulado++
            quadrosVistos++
            if (nAcumulado == quadrosBloco) fecharBloco()
        }
    }

    private fun fecharBloco() {
        val rms = sqrt(acumulado / nAcumulado)
        val db = if (rms <= 0.0) -120.0 else 20 * log10(rms)
        acumulado = 0.0
        nAcumulado = 0
        picos.addLast(db)
        while (picos.size > janelaPicoMs / blocoMs) picos.removeFirst()
        val pico = picos.max()
        val nivel = if (pico - pisoDbfs < 1e-6) 0f else ((db - pisoDbfs) / (pico - pisoDbfs)).coerceIn(0.0, 1.0).toFloat()
        val inicioUs = (quadrosVistos - quadrosBloco) * 1_000_000L / taxa
        synchronized(fila) { fila.addLast(Medida(inicioUs, nivel)) }
    }

    override fun onFlush(streamMetadata: AudioProcessor.StreamMetadata) = zerar()

    override fun onFlush() = zerar()

    override fun onReset() = zerar()

    private fun zerar() {
        synchronized(fila) {
            fila.clear()
            ultimo = 0f
        }
        picos.clear()
        acumulado = 0.0
        nAcumulado = 0
        quadrosVistos = 0
        taxa = 0
    }

    companion object {
        const val PISO_DBFS = -50.0
        const val JANELA_PICO_MS = 1500
        const val BLOCO_MS = 20
    }
}
