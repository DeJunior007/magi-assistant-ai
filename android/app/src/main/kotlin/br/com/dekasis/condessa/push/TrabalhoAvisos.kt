package br.com.dekasis.condessa.push

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequest
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.util.concurrent.TimeUnit

/**
 * Recaída sem distribuidor UnifiedPush (spec §6, design §6): a cada 30 min com rede, `GET
 * /v1/feed?n=10` e notifica `tarefa`/`noticia` novos ([FiltroFeed]). `confirma` não cabe aqui (expira
 * em 120 s).
 */
class TrabalhoAvisos(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {

    override suspend fun doWork(): Result {
        val ctx = applicationContext
        val prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val cards = runCatching { Push.api(ctx).feed(antes = null, n = 10) }.getOrElse { return Result.retry() }
        val r = FiltroFeed.novos(cards, prefs.getString(MARCA, null))
        if (!Push.appVisivel()) NotificadorAndroid(ctx).let { n -> r.avisos.forEach(n::mostrar) }
        prefs.edit().putString(MARCA, r.marca).apply()
        return Result.success()
    }

    companion object {
        private const val PREFS = "avisos"
        private const val MARCA = "marca_feed"

        /** O pedido periódico (exposto para o teste conferir período e restrição). */
        fun pedido(periodoMin: Long, exigeRede: Boolean): PeriodicWorkRequest =
            PeriodicWorkRequestBuilder<TrabalhoAvisos>(periodoMin, TimeUnit.MINUTES)
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(if (exigeRede) NetworkType.CONNECTED else NetworkType.NOT_REQUIRED)
                        .build(),
                )
                .build()
    }
}

/** [Agendador] de verdade (WorkManager, trabalho único por nome). */
class AgendadorWorkManager(private val ctx: Context) : Agendador {
    override fun agendarPeriodico(nome: String, periodoMin: Long, exigeRede: Boolean) {
        WorkManager.getInstance(ctx)
            .enqueueUniquePeriodicWork(nome, ExistingPeriodicWorkPolicy.KEEP, TrabalhoAvisos.pedido(periodoMin, exigeRede))
    }

    override fun cancelar(nome: String) {
        WorkManager.getInstance(ctx).cancelUniqueWork(nome)
    }
}
