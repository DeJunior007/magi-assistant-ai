package br.com.dekasis.condessa.voz.android

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.KeyEvent
import androidx.annotation.OptIn
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.SimpleBasePlayer
import androidx.media3.common.util.UnstableApi
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import br.com.dekasis.condessa.voz.logica.Gatilho
import com.google.common.collect.ImmutableList
import com.google.common.util.concurrent.Futures
import com.google.common.util.concurrent.ListenableFuture

/** Quem atende o botão do fone; o `:app` liga à máquina da Condessa e à `PipelineVoz`. */
interface PortaBotao {
    fun acordar(gatilho: Gatilho)
    fun pararFala()
}

/**
 * Regras da sessão, sem Android (CA-M19): botão → [PortaBotao] e prazo de 10 min depois da última
 * fala. [falando] espelha o estado `FALANDO` da máquina. Chamar na thread principal. dono: A3.3.
 */
class ControleSessao(private val relogio: () -> Long) {
    var porta: PortaBotao? = null
    internal var aoMudar: (() -> Unit)? = null
    private var aberto = false
    private var ultimaFalaMs: Long? = null

    var falando = false
        private set

    /**
     * O Media3 chama o callback antes de filtrar `ACTION_DOWN`: o mesmo toque chega duas vezes e só a
     * descida conta (senão o `ACTION_UP` de quem parou a fala já acordava). Sempre consome: outro
     * botão não pode mexer no player.
     */
    fun tratarBotao(tecla: Int, acao: Int, repeticao: Int): Boolean {
        val botaoDeVoz = tecla == KeyEvent.KEYCODE_HEADSETHOOK || tecla == KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE
        if (botaoDeVoz && acao == KeyEvent.ACTION_DOWN && repeticao == 0) {
            if (falando) porta?.pararFala() else porta?.acordar(Gatilho.BOTAO_BT)
        }
        return true
    }

    fun appAberto(aberto: Boolean) {
        this.aberto = aberto
        aoMudar?.invoke()
    }

    fun marcarFalando(falando: Boolean) {
        if (falando != this.falando) ultimaFalaMs = relogio()
        this.falando = falando
        aoMudar?.invoke()
    }

    /** [SEM_PRAZO] com o app aberto ou falando; 0 = a sessão deve encerrar. */
    fun restanteMs(): Long {
        if (aberto || falando) return SEM_PRAZO
        val ultima = ultimaFalaMs ?: return 0
        return (ultima + PRAZO_MS - relogio()).coerceAtLeast(0)
    }

    companion object {
        const val PRAZO_MS = 10 * 60 * 1000L
        const val SEM_PRAZO = Long.MAX_VALUE
    }
}

/**
 * Media3 (spec §5.4): botão BT e FGS `mediaPlayback` com a notificação mínima "Condessa pronta",
 * ativos com o app aberto e até 10 min depois da última fala. O áudio continua no `Tocador`; o
 * [PlayerSessao] só mostra ao sistema que a sessão está tocando. dono: A3.3.
 */
@OptIn(UnstableApi::class)
class SessaoMidia : MediaSessionService() {
    private val principal = Handler(Looper.getMainLooper())
    private val rever = Runnable { reverPrazo() }
    private lateinit var player: PlayerSessao
    private lateinit var sessao: MediaSession

    override fun onCreate() {
        super.onCreate()
        player = PlayerSessao(Looper.getMainLooper())
        val construtor = MediaSession.Builder(this, player).setCallback(Botoes)
        abrirApp()?.let { construtor.setSessionActivity(it) }
        sessao = construtor.build()
        addSession(sessao)
        controle.aoMudar = { reverPrazo() }
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession = sessao

    /** Sem reinício pegajoso: o FGS não pode voltar sozinho com o app em segundo plano. */
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        super.onStartCommand(intent, flags, startId)
        try {
            startForeground(ID_NOTIFICACAO, notificacao(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
            reverPrazo()
        } catch (_: IllegalStateException) {
            // ForegroundServiceStartNotAllowedException (API 31+): pedido com o app em segundo plano.
            stopSelf()
        }
        return START_NOT_STICKY
    }

    /** A notificação é só a nossa; a padrão do Media3 mostraria controles de player. */
    override fun onUpdateNotification(session: MediaSession, startInForegroundRequired: Boolean) = Unit

    /** Fechar pela lista de recentes não derruba: quem encerra é o prazo. */
    override fun onTaskRemoved(rootIntent: Intent?) = Unit

    override fun onDestroy() {
        principal.removeCallbacks(rever)
        controle.aoMudar = null
        sessao.release()
        player.release()
        super.onDestroy()
    }

    private fun reverPrazo() {
        principal.removeCallbacks(rever)
        player.falando = controle.falando
        val restante = controle.restanteMs()
        if (restante == 0L) {
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf()
        } else if (restante != ControleSessao.SEM_PRAZO) {
            principal.postDelayed(rever, restante)
        }
    }

    private fun notificacao(): Notification {
        val canal = NotificationChannel(CANAL, "Sessão de voz", NotificationManager.IMPORTANCE_MIN)
        getSystemService(NotificationManager::class.java).createNotificationChannel(canal)
        return Notification.Builder(this, CANAL)
            .setSmallIcon(applicationInfo.icon)
            .setContentTitle("Condessa pronta")
            .setContentIntent(abrirApp())
            .setCategory(Notification.CATEGORY_SERVICE)
            .setOngoing(true)
            .build()
    }

    private fun abrirApp(): PendingIntent? = packageManager.getLaunchIntentForPackage(packageName)?.let {
        PendingIntent.getActivity(this, 0, it, PendingIntent.FLAG_IMMUTABLE)
    }

    private object Botoes : MediaSession.Callback {
        override fun onMediaButtonEvent(
            session: MediaSession,
            controllerInfo: MediaSession.ControllerInfo,
            intent: Intent,
        ): Boolean {
            val tecla = tecla(intent) ?: return false
            return controle.tratarBotao(tecla.keyCode, tecla.action, tecla.repeatCount)
        }

        @Suppress("DEPRECATION")
        private fun tecla(intent: Intent): KeyEvent? =
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                intent.getParcelableExtra(Intent.EXTRA_KEY_EVENT, KeyEvent::class.java)
            } else {
                intent.getParcelableExtra(Intent.EXTRA_KEY_EVENT)
            }
    }

    /** Sem áudio próprio: espelha a fala e não aceita comando nenhum além de play/pause, que não faz nada. */
    private class PlayerSessao(looper: Looper) : SimpleBasePlayer(looper) {
        var falando = false
            set(valor) {
                if (field == valor) return
                field = valor
                invalidateState()
            }

        override fun getState(): State = State.Builder()
            .setAvailableCommands(Player.Commands.Builder().add(Player.COMMAND_PLAY_PAUSE).build())
            .setPlaylist(ImmutableList.of(MediaItemData.Builder("fala").setMediaItem(MediaItem.EMPTY).build()))
            .setPlaybackState(if (falando) Player.STATE_READY else Player.STATE_IDLE)
            .setPlayWhenReady(falando, Player.PLAY_WHEN_READY_CHANGE_REASON_USER_REQUEST)
            .build()

        override fun handleSetPlayWhenReady(playWhenReady: Boolean): ListenableFuture<*> = Futures.immediateVoidFuture()
    }

    companion object {
        /** Mesmo id de `Canal.MIDIA` (`:app`, que este módulo não enxerga). */
        const val CANAL = "midia"
        private const val ID_NOTIFICACAO = 1001

        /** Único: o sistema cria o serviço e o `:app` liga a [ControleSessao.porta] antes de [abrir]. */
        val controle = ControleSessao(SystemClock::elapsedRealtime)

        /** App em primeiro plano (`ON_START`): o Android proíbe subir o FGS em segundo plano. */
        fun abrir(context: Context) {
            controle.appAberto(true)
            context.startForegroundService(Intent(context, SessaoMidia::class.java))
        }

        /** App saiu do primeiro plano (`ON_STOP`): o serviço segue até o fim do prazo. */
        fun fechar() = controle.appAberto(false)
    }
}
