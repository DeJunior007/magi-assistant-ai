package br.com.dekasis.condessa.push

import android.Manifest
import android.app.ActivityManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import br.com.dekasis.condessa.MainActivity
import br.com.dekasis.condessa.R
import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.Cofre
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.unifiedpush.android.connector.FailedReason
import org.unifiedpush.android.connector.PushService
import org.unifiedpush.android.connector.UnifiedPush
import org.unifiedpush.android.connector.data.PushEndpoint
import org.unifiedpush.android.connector.data.PushMessage

/**
 * Dependências do push. A ligação no `Grafo`/`App` (A4.x) põe as instâncias do app; sem ela, o push
 * monta as suas a partir do `Cofre` do aparelho.
 */
object Push {
    const val EXTRA_URL = "br.com.dekasis.condessa.URL"
    private const val PREFS = "push"
    private const val ENDPOINT = "endpoint"

    @Volatile var cofre: Cofre? = null
    @Volatile var api: ClienteAyanami? = null
    internal val escopo = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    internal fun cofre(ctx: Context): Cofre = cofre ?: Cofre.doAparelho(ctx.applicationContext).also { cofre = it }
    internal fun api(ctx: Context): ClienteAyanami = api ?: ApiAyanami(cofre(ctx)).also { api = it }

    /** Par do app: lê do `Cofre` ou gera e grava (spec §6). */
    @Synchronized
    fun chaves(ctx: Context): ChavesPush {
        val c = cofre(ctx)
        return ChavesPush.ler(c.ler(Cofre.PUSH_PRIVADA)) ?: ChavesPush.gerar().also { c.gravar(Cofre.PUSH_PRIVADA, it.serializar()) }
    }

    internal fun endpoint(ctx: Context): String? = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(ENDPOINT, null)
    internal fun guardarEndpoint(ctx: Context, url: String?) =
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(ENDPOINT, url).apply()

    /**
     * Chamado na abertura do app depois de pareado: com distribuidor registra no UnifiedPush; sem,
     * agenda a recaída de 30 min (CA-M22).
     */
    fun iniciar(ctx: Context) {
        val distribuidores = UnifiedPush.getDistributors(ctx)
        RecaidaAvisos.ajustar(distribuidores, AgendadorWorkManager(ctx))
        if (distribuidores.isNotEmpty()) {
            UnifiedPush.tryUseCurrentOrDefaultDistributor(ctx) { ok -> if (ok) UnifiedPush.register(ctx) }
        }
    }

    /** App em primeiro plano → o SSE já entrega (spec §6). */
    fun appVisivel(): Boolean = ActivityManager.RunningAppProcessInfo().also(ActivityManager::getMyMemoryState)
        .importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND
}

/** Notificação Android do [Aviso]: id estável pela `chave`, `setOnlyAlertOnce`, toque → `url`. */
class NotificadorAndroid(private val ctx: Context) : Notificador {
    override fun mostrar(aviso: Aviso) {
        Canais.criar(ctx)
        val permitido = android.os.Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        if (!permitido) return
        val abrir = Intent(ctx, MainActivity::class.java)
            .setAction(Intent.ACTION_VIEW)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
            .putExtra(Push.EXTRA_URL, aviso.url)
        val pi = PendingIntent.getActivity(
            ctx, aviso.chave.hashCode(), abrir, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val n = NotificationCompat.Builder(ctx, aviso.canal.id)
            .setSmallIcon(R.drawable.ic_condessa_frente)
            .setContentTitle(aviso.titulo)
            .setContentText(aviso.texto)
            .setOnlyAlertOnce(true)
            .setAutoCancel(true)
            .setContentIntent(pi)
            .build()
        try {
            NotificationManagerCompat.from(ctx).notify(aviso.chave, ID, n)
        } catch (_: SecurityException) {
            // permissão retirada entre a checagem e o notify
        }
    }

    private companion object { const val ID = 1 }
}

/** Connector UnifiedPush 3.x (spec §6): endpoint → `assinar`; mensagem → decifra → notifica. */
class ReceptorPush : PushService() {

    override fun onNewEndpoint(endpoint: PushEndpoint, instance: String) {
        val ctx = applicationContext
        Push.guardarEndpoint(ctx, endpoint.url)
        RecaidaAvisos.ajustar(listOf("atual"), AgendadorWorkManager(ctx))
        Push.escopo.launch {
            val chaves = Push.chaves(ctx)
            runCatching { Push.api(ctx).assinarPush(endpoint.url, chaves.p256dh, chaves.authB64) }
        }
    }

    override fun onMessage(message: PushMessage, instance: String) {
        val ctx = applicationContext
        // O connector decifra se a mensagem veio para as chaves dele; as nossas (spec §6) passam aqui.
        val claro = if (message.decrypted) message.content else DecifradorWebPush(Push.chaves(ctx)).decifrar(message.content)
        claro ?: return
        RoteadorPush(NotificadorAndroid(ctx), Push::appVisivel).receber(claro)
    }

    override fun onRegistrationFailed(reason: FailedReason, instance: String) {
        RecaidaAvisos.ajustar(emptyList(), AgendadorWorkManager(applicationContext))
    }

    override fun onUnregistered(instance: String) {
        val ctx = applicationContext
        val url = Push.endpoint(ctx) ?: return
        Push.guardarEndpoint(ctx, null)
        RecaidaAvisos.ajustar(UnifiedPush.getDistributors(ctx), AgendadorWorkManager(ctx))
        Push.escopo.launch { runCatching { desassinar(ctx, url) } }
    }

    /** `DELETE /v1/push/assinar` (o `ClienteAyanami` ainda não tem o verbo: usa o `http` guardado). */
    private fun desassinar(ctx: Context, endpoint: String) {
        val api = Push.api(ctx) as? ApiAyanami ?: return
        val base = Push.cofre(ctx).ler(Cofre.BASE) ?: return
        val corpo = buildJsonObject { put("endpoint", endpoint) }.toString().toRequestBody("application/json".toMediaType())
        val pedido = Request.Builder().url(base.trimEnd('/') + "/v1/push/assinar").delete(corpo)
            .apply { api.cabecalhos().forEach { (k, v) -> header(k, v) } }.build()
        api.http.newCall(pedido).execute().close()
    }
}
