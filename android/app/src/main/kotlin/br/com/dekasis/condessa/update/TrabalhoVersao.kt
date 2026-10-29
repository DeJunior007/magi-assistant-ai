package br.com.dekasis.condessa.update

import android.content.Context
import android.util.Log
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import br.com.dekasis.condessa.App
import br.com.dekasis.condessa.estado.EstadoCondessa
import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.ApkRecusado
import br.com.dekasis.condessa.rede.android.Atualizador
import br.com.dekasis.condessa.rede.android.AtualizadorReal
import br.com.dekasis.condessa.rede.android.Cofre
import br.com.dekasis.condessa.rede.android.EstadoUpdate
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import java.io.File
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map

/**
 * WorkManager periódico 6 h com rede (spec §7) e uma vez "ao abrir"/"Procurar atualização"
 * ([agora]). Corte de rede → `retry`; recusa/erro da Ayanami → espera a próxima rodada. dono: A5.1.
 */
class TrabalhoVersao(contexto: Context, params: WorkerParameters) : CoroutineWorker(contexto, params) {
    override suspend fun doWork(): Result {
        val app = applicationContext
        return try {
            UpdateApp.ciclo(UpdateApp.atualizador(app)) { PermissaoInstalar.pode(app) }
            Result.success()
        } catch (e: ErroAyanami.SemConexao) {
            Result.retry()
        } catch (e: ApkRecusado) {
            Log.i(TAG, e.message.orEmpty())
            Result.success()
        } catch (e: ErroAyanami) {
            Log.i(TAG, "update_erro:${e.javaClass.simpleName}")
            Result.success()
        }
    }

    companion object {
        private const val TAG = "condessa"
        const val PERIODICO = "versao"
        const val UMA_VEZ = "versao-agora"

        private val comRede = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

        fun agendar(context: Context) {
            val req = PeriodicWorkRequestBuilder<TrabalhoVersao>(6, TimeUnit.HOURS).setConstraints(comRede).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(PERIODICO, ExistingPeriodicWorkPolicy.KEEP, req)
        }

        /** Ao abrir e no botão "Procurar atualização" dos Ajustes: o mesmo fluxo, na hora. */
        fun agora(context: Context) {
            val req = OneTimeWorkRequestBuilder<TrabalhoVersao>().setConstraints(comRede).build()
            WorkManager.getInstance(context).enqueueUniqueWork(UMA_VEZ, ExistingWorkPolicy.KEEP, req)
        }
    }
}

/** Montagem do atualizador do app e o ciclo testável sem Android. dono: A5.1. */
object UpdateApp {
    private val estadoMut = MutableStateFlow<EstadoUpdate>(EstadoUpdate.Nada)

    /** Para os Ajustes ("atualização disponível") e para a tela A (bloqueio, R8.4). */
    val estado: StateFlow<EstadoUpdate> = estadoMut.asStateFlow()

    @Volatile private var unico: AtualizadorReal? = null

    /** `ApiAyanami` própria até o `Grafo` (A4.x) ter a dele; espera DORMINDO pela `MaquinaCondessa`. */
    @Synchronized fun atualizador(context: Context): AtualizadorReal = unico ?: run {
        val app = context.applicationContext
        val dormindo = (app as? App)?.grafo?.maquina?.estado?.map { it.condessa == EstadoCondessa.DORMINDO } ?: flowOf(true)
        AtualizadorReal(
            cliente = ApiAyanami(Cofre.doAparelho(app)),
            dir = File(app.cacheDir, "update"),
            plataforma = PlataformaPm(app),
            instalacao = Instalador(app),
            dormindo = dormindo,
            log = { Log.i("condessa", it) },
        ).also { unico = it }
    }

    /**
     * verificar → se há versão nova, baixa e confere → instala só com permissão (sem ela o estado fica
     * publicado para os Ajustes). Obrigatória = `minimo` > instalado, logo `versionCode` também é maior.
     */
    suspend fun ciclo(a: Atualizador, podeInstalar: () -> Boolean): EstadoUpdate {
        val e = a.verificar()
        estadoMut.value = e
        val v = when (e) {
            is EstadoUpdate.Disponivel -> e.v
            is EstadoUpdate.Obrigatoria -> e.v
            EstadoUpdate.Nada -> return e
        }
        val apk = a.baixarEConferir(v)
        if (podeInstalar()) a.instalar(apk)
        return e
    }
}
