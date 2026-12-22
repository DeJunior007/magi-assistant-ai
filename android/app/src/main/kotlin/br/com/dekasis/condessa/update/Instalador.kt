package br.com.dekasis.condessa.update

import android.annotation.SuppressLint
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.content.IntentCompat
import br.com.dekasis.condessa.rede.android.PortaInstalacao
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/**
 * `PackageInstaller.Session` `MODE_FULL_INSTALL` (spec §7); API 31+ sem ação do usuário. Sem
 * `setRequestUpdateOwnership`: só vale na 1ª instalação (em atualização o Android ignora) e pede uma permissão
 * a mais. `STATUS_PENDING_USER_ACTION` → notificação "Atualização pronta — toque para instalar" (canal
 * `update`) com o `Intent` de confirmação. dono: A5.1.
 */
class Instalador(context: Context) : PortaInstalacao {
    private val app = context.applicationContext

    override suspend fun instalar(apk: File) = withContext(Dispatchers.IO) {
        if (!PermissaoInstalar.pode(app)) throw SemPermissaoInstalar()
        registrarRetorno(app)
        val pi = app.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(app.packageName)
            setSize(apk.length())
            if (Build.VERSION.SDK_INT >= 31) setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
        }
        val id = pi.createSession(params)
        try {
            pi.openSession(id).use { s ->
                s.openWrite("condessa.apk", 0, apk.length()).use { saida ->
                    apk.inputStream().use { it.copyTo(saida) }
                    s.fsync(saida)
                }
                val retorno = Intent(ACAO_RETORNO).setPackage(app.packageName).putExtra(EXTRA_APK, apk.path)
                val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE // o sistema preenche os extras
                s.commit(PendingIntent.getBroadcast(app, id, retorno, flags).intentSender)
            }
        } catch (e: Exception) {
            runCatching { pi.abandonSession(id) }
            throw e
        }
    }

    companion object {
        const val CANAL = "update"
        private const val ACAO_RETORNO = "br.com.dekasis.condessa.update.RETORNO"
        private const val EXTRA_APK = "apk"
        private const val NOTIFICACAO = 0x5A1
        private const val TAG = "condessa"

        @Volatile private var registrado = false

        /** Receptor dinâmico (sem mexer no manifesto): vive com o processo do app. */
        @Synchronized private fun registrarRetorno(app: Context) {
            if (registrado) return
            ContextCompat.registerReceiver(
                app, Retorno(), IntentFilter(ACAO_RETORNO), ContextCompat.RECEIVER_NOT_EXPORTED,
            )
            registrado = true
        }

        @SuppressLint("MissingPermission") // conferida em areNotificationsEnabled()
        internal fun avisarConfirmacao(app: Context, confirmar: Intent) {
            val nm = NotificationManagerCompat.from(app)
            if (!nm.areNotificationsEnabled()) return
            garantirCanal(app)
            val toque = PendingIntent.getActivity(
                app, NOTIFICACAO, confirmar.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            val n = NotificationCompat.Builder(app, CANAL)
                .setSmallIcon(android.R.drawable.stat_sys_download_done)
                .setContentTitle("Atualização pronta — toque para instalar")
                .setContentIntent(toque)
                .setAutoCancel(true)
                .build()
            nm.notify(NOTIFICACAO, n)
        }

        /** Idempotente: se os `Canais` (A6.1) já criaram, não mexe. */
        private fun garantirCanal(app: Context) {
            val nm = app.getSystemService(NotificationManager::class.java) ?: return
            if (nm.getNotificationChannel(CANAL) == null) {
                nm.createNotificationChannel(NotificationChannel(CANAL, "Atualizações", NotificationManager.IMPORTANCE_DEFAULT))
            }
        }
    }

    private class Retorno : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
            when (status) {
                PackageInstaller.STATUS_PENDING_USER_ACTION ->
                    IntentCompat.getParcelableExtra(intent, Intent.EXTRA_INTENT, Intent::class.java)
                        ?.let { avisarConfirmacao(context.applicationContext, it) }
                PackageInstaller.STATUS_SUCCESS -> intent.getStringExtra(EXTRA_APK)?.let { File(it).delete() }
                else -> Log.i(TAG, "update_falhou:$status")
            }
        }
    }
}

/** Sem `canRequestPackageInstalls()`: a tela pede (uma vez) ou mostra a faixa nos Ajustes. */
class SemPermissaoInstalar : Exception("update_sem_permissao")
