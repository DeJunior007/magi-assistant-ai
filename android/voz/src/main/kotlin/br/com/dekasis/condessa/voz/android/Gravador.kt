package br.com.dekasis.condessa.voz.android

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import br.com.dekasis.condessa.voz.logica.Nivel

/**
 * Microfone (R2.5): só o [PipelineVozReal] abre e fecha, e só para gravar um turno ou escutar o
 * wake word com o app aberto (o FGS do R2.4 usa o mesmo pipeline). PCM16 16 kHz mono. O teste usa
 * um falso que conta as aberturas (CA-M19).
 */
interface Microfone {
    /** Abre a captura; `false` = sem permissão ou sem dispositivo. */
    fun abrir(): Boolean

    /** Enche [destino] (bloqueia até completar); devolve as amostras lidas, `<= 0` = erro/fechado. */
    suspend fun ler(destino: ShortArray): Int

    /** Liga/desliga o `AcousticEchoCanceler` (em `FALANDO`, se o aparelho tiver; spec §5.2). */
    fun eco(ligado: Boolean)

    fun fechar()
}

/** `AudioRecord(VOICE_RECOGNITION, 16000, MONO, PCM_16BIT)` (spec §5.1). dono: A3.2. */
class Gravador(private val fonte: Int = MediaRecorder.AudioSource.VOICE_RECOGNITION) : Microfone {
    private var gravador: AudioRecord? = null
    private var aec: AcousticEchoCanceler? = null
    private var ecoLigado = false

    @SuppressLint("MissingPermission") // o :app pede RECORD_AUDIO antes de ligar a voz
    @Synchronized
    override fun abrir(): Boolean {
        if (gravador != null) return true
        val minimo = AudioRecord.getMinBufferSize(TAXA, CANAL, FORMATO)
        if (minimo <= 0) return false
        val r = try {
            AudioRecord(fonte, TAXA, CANAL, FORMATO, maxOf(minimo, Nivel.AMOSTRAS_BLOCO * 2 * 4))
        } catch (_: SecurityException) {
            return false
        } catch (_: IllegalArgumentException) {
            return false
        }
        if (r.state != AudioRecord.STATE_INITIALIZED) {
            r.release()
            return false
        }
        try {
            r.startRecording()
        } catch (_: IllegalStateException) {
            r.release()
            return false
        }
        gravador = r
        aplicarEco()
        return true
    }

    override suspend fun ler(destino: ShortArray): Int {
        val r = gravador ?: return -1
        var lidos = 0
        while (lidos < destino.size) {
            val n = r.read(destino, lidos, destino.size - lidos)
            if (n <= 0) return if (lidos > 0) lidos else n
            lidos += n
        }
        return lidos
    }

    @Synchronized
    override fun eco(ligado: Boolean) {
        ecoLigado = ligado
        aplicarEco()
    }

    @Synchronized
    override fun fechar() {
        aec?.release()
        aec = null
        gravador?.let {
            try {
                it.stop()
            } catch (_: IllegalStateException) {
            }
            it.release()
        }
        gravador = null
    }

    private fun aplicarEco() {
        val r = gravador ?: return
        if (!ecoLigado) {
            aec?.enabled = false
            return
        }
        if (aec == null && AcousticEchoCanceler.isAvailable()) aec = AcousticEchoCanceler.create(r.audioSessionId)
        aec?.enabled = true
    }

    companion object {
        const val TAXA = 16_000
        private const val CANAL = AudioFormat.CHANNEL_IN_MONO
        private const val FORMATO = AudioFormat.ENCODING_PCM_16BIT
    }
}
