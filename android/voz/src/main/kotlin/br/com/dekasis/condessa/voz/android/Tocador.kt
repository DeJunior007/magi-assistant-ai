package br.com.dekasis.condessa.voz.android

import android.content.Context
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.okhttp.OkHttpDataSource
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.audio.AudioSink
import androidx.media3.exoplayer.audio.DefaultAudioSink
import androidx.media3.exoplayer.source.ProgressiveMediaSource
import androidx.media3.extractor.ExtractorsFactory
import androidx.media3.extractor.ogg.OggExtractor
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import okhttp3.Call

/** Saída da fala; o [PipelineVozReal] a usa e o teste a troca por uma falsa. */
interface SaidaFala {
    /** 0..1, já atrasado pela latência de saída. */
    val nivel: StateFlow<Float>

    fun tocar(url: String, cabecalhos: Map<String, String>, ouvinte: Ouvinte)

    /** Para sem avisar [Ouvinte.acabou] (quem para já sabe: barge-in). */
    fun parar()

    interface Ouvinte {
        fun comecou()

        /** Fim normal ou erro (ex.: `410`: o orquestrador mostra só a legenda). */
        fun acabou()
    }
}

/**
 * ExoPlayer (Media3) tocando `GET /v1/turno/{id}/audio` em fluxo (spec §5.3): `OkHttpDataSource`
 * com o mesmo `OkHttpClient` da `ApiAyanami` (guarda de host + `Authorization` em [cabecalhos]),
 * `ProgressiveMediaSource` + `OggExtractor`, e o [AmplitudeProcessor] no `DefaultAudioSink`. O
 * [nivel] é lido a ~60 Hz pela posição do player (já corrigida pelo `AudioTrack.getTimestamp`).
 * Chamar na thread principal; [escopo] = `Dispatchers.Main`. dono: A3.2.
 */
@OptIn(UnstableApi::class)
class Tocador(
    private val context: Context,
    private val http: Call.Factory,
    private val escopo: CoroutineScope,
) : SaidaFala {
    private val amplitude = AmplitudeProcessor()
    private val _nivel = MutableStateFlow(0f)
    override val nivel: StateFlow<Float> = _nivel.asStateFlow()
    private var player: ExoPlayer? = null
    private var ouvinte: SaidaFala.Ouvinte? = null
    private var comecou = false
    private var vigia: Job? = null

    private val eventos = object : Player.Listener {
        override fun onIsPlayingChanged(isPlaying: Boolean) {
            if (isPlaying && !comecou) {
                comecou = true
                ouvinte?.comecou()
            }
        }

        override fun onPlaybackStateChanged(playbackState: Int) {
            if (playbackState == Player.STATE_ENDED) terminar()
        }

        override fun onPlayerError(error: PlaybackException) = terminar()
    }

    override fun tocar(url: String, cabecalhos: Map<String, String>, ouvinte: SaidaFala.Ouvinte) {
        parar()
        this.ouvinte = ouvinte
        comecou = false
        val p = player ?: criar().also { player = it }
        val dados = OkHttpDataSource.Factory(http).setDefaultRequestProperties(cabecalhos)
        val extratores = ExtractorsFactory { arrayOf(OggExtractor()) }
        p.setMediaSource(ProgressiveMediaSource.Factory(dados, extratores).createMediaSource(MediaItem.fromUri(url)))
        p.prepare()
        p.play()
        vigia = escopo.launch {
            while (isActive) {
                _nivel.value = amplitude.nivelEm(p.currentPosition * 1000)
                delay(QUADRO_MS)
            }
        }
    }

    override fun parar() {
        ouvinte = null
        vigia?.cancel()
        vigia = null
        player?.stop()
        player?.clearMediaItems()
        _nivel.value = 0f
    }

    fun liberar() {
        parar()
        player?.release()
        player = null
    }

    private fun terminar() {
        val o = ouvinte
        parar()
        o?.acabou()
    }

    private fun criar(): ExoPlayer {
        val renderizadores = object : DefaultRenderersFactory(context) {
            override fun buildAudioSink(
                context: Context,
                enableFloatOutput: Boolean,
                enableAudioTrackPlaybackParams: Boolean,
            ): AudioSink = DefaultAudioSink.Builder(context)
                .setAudioProcessors(arrayOf<AudioProcessor>(amplitude))
                .build()
        }
        val atributos = AudioAttributes.Builder()
            .setUsage(C.USAGE_ASSISTANT)
            .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
            .build()
        return ExoPlayer.Builder(context, renderizadores).build().also {
            it.setAudioAttributes(atributos, false)
            it.addListener(eventos)
        }
    }

    companion object {
        private const val QUADRO_MS = 16L
    }
}
