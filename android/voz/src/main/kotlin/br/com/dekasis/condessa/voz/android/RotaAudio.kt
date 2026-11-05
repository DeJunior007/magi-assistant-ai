package br.com.dekasis.condessa.voz.android

import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Build
import kotlin.coroutines.resume
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull

/** Ajuste "saída de áudio" (spec §5.4, prefs `saida_audio`). */
enum class AjusteSaida { AUTOMATICO, SEMPRE_ALTO_FALANTE }

/** O que a [RotaAudio] pede ao `AudioManager`; o teste troca por uma falsa. */
interface PlataformaRota {
    /** [RotaAudio.Saida.BLUETOOTH], [RotaAudio.Saida.FONE] (com fio) ou null (sem fone). */
    fun foneConectado(): RotaAudio.Saida?

    /** API 31+: `setCommunicationDevice`; API 29–30: `startBluetoothSco` e espera `CONNECTED`. */
    suspend fun ligarBluetooth(): Boolean

    fun soltarBluetooth()

    fun usarAltoFalante()

    fun soltarAltoFalante()
}

/**
 * Rota do turno (spec §5.4): [ligar] antes de gravar (o resultado vai em `gravarTurno`), [soltar]
 * depois da fala, para o fone voltar ao A2DP. Fone com fio o sistema já roteia sozinho. Sem resposta
 * do SCO em 2 s, fica no microfone do aparelho. Chamar na thread principal. dono: A3.3.
 */
class RotaAudio(private val plataforma: PlataformaRota) {
    constructor(context: Context) : this(PlataformaAudioManager(context))

    enum class Saida { ALTO_FALANTE, FONE, BLUETOOTH }

    var ajuste: AjusteSaida = AjusteSaida.AUTOMATICO
    private var presa: Saida? = null

    /** Com a rota já presa (barge-in: novo turno antes do [soltar]) devolve a mesma, sem refazer o SCO. */
    suspend fun ligar(): Saida {
        presa?.let { return it }
        if (ajuste == AjusteSaida.SEMPRE_ALTO_FALANTE) {
            plataforma.usarAltoFalante()
            presa = Saida.ALTO_FALANTE
            return Saida.ALTO_FALANTE
        }
        return when (plataforma.foneConectado()) {
            Saida.BLUETOOTH -> if (prenderBluetooth()) Saida.BLUETOOTH else Saida.ALTO_FALANTE
            Saida.FONE -> Saida.FONE
            else -> Saida.ALTO_FALANTE
        }
    }

    /** Idempotente: só desfaz o que o [ligar] prendeu. */
    fun soltar() {
        when (presa) {
            Saida.BLUETOOTH -> plataforma.soltarBluetooth()
            Saida.ALTO_FALANTE -> plataforma.soltarAltoFalante()
            else -> Unit
        }
        presa = null
    }

    private suspend fun prenderBluetooth(): Boolean {
        val ligou = try {
            withTimeoutOrNull(ESPERA_SCO_MS) { plataforma.ligarBluetooth() } == true
        } catch (e: CancellationException) {
            plataforma.soltarBluetooth()
            throw e
        }
        if (ligou) presa = Saida.BLUETOOTH else plataforma.soltarBluetooth()
        return ligou
    }

    companion object {
        const val ESPERA_SCO_MS = 2_000L
    }
}

private class PlataformaAudioManager(context: Context) : PlataformaRota {
    private val contexto = context.applicationContext
    private val audio = contexto.getSystemService(AudioManager::class.java)

    override fun foneConectado(): RotaAudio.Saida? {
        val tipos = dispositivos().map { it.type }
        return when {
            tipos.any { it in TIPOS_BLUETOOTH } -> RotaAudio.Saida.BLUETOOTH
            tipos.any { it in TIPOS_COM_FIO } -> RotaAudio.Saida.FONE
            else -> null
        }
    }

    override suspend fun ligarBluetooth(): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) return ligarSco()
        val fone = audio.availableCommunicationDevices.firstOrNull { it.type in TIPOS_BLUETOOTH } ?: return false
        return audio.setCommunicationDevice(fone)
    }

    @Suppress("DEPRECATION")
    override fun soltarBluetooth() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) audio.clearCommunicationDevice() else audio.stopBluetoothSco()
    }

    @Suppress("DEPRECATION")
    override fun usarAltoFalante() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) {
            audio.isSpeakerphoneOn = true
            return
        }
        audio.availableCommunicationDevices.firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER }
            ?.let { audio.setCommunicationDevice(it) }
    }

    @Suppress("DEPRECATION")
    override fun soltarAltoFalante() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) audio.clearCommunicationDevice() else audio.isSpeakerphoneOn = false
    }

    private fun dispositivos(): List<AudioDeviceInfo> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            audio.availableCommunicationDevices
        } else {
            audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS).toList()
        }

    /** O broadcast é pegajoso: o estado antigo que chega no registro não conta. */
    @Suppress("DEPRECATION")
    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    private suspend fun ligarSco(): Boolean = suspendCancellableCoroutine { c ->
        val receptor = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context, intent: Intent) {
                if (isInitialStickyBroadcast) return
                val estado = intent.getIntExtra(AudioManager.EXTRA_SCO_AUDIO_STATE, AudioManager.SCO_AUDIO_STATE_ERROR)
                if (estado != AudioManager.SCO_AUDIO_STATE_CONNECTED && estado != AudioManager.SCO_AUDIO_STATE_ERROR) return
                contexto.unregisterReceiver(this)
                if (c.isActive) c.resume(estado == AudioManager.SCO_AUDIO_STATE_CONNECTED)
            }
        }
        contexto.registerReceiver(receptor, IntentFilter(AudioManager.ACTION_SCO_AUDIO_STATE_UPDATED))
        c.invokeOnCancellation { runCatching { contexto.unregisterReceiver(receptor) } }
        audio.startBluetoothSco()
    }

    private companion object {
        val TIPOS_BLUETOOTH = setOf(AudioDeviceInfo.TYPE_BLUETOOTH_SCO, AudioDeviceInfo.TYPE_BLE_HEADSET)
        val TIPOS_COM_FIO = setOf(
            AudioDeviceInfo.TYPE_WIRED_HEADSET,
            AudioDeviceInfo.TYPE_WIRED_HEADPHONES,
            AudioDeviceInfo.TYPE_USB_HEADSET,
        )
    }
}
