package br.com.dekasis.condessa.push

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context

/** Importância do canal sem depender do Android (mapeada em [Canais.criar]). */
enum class Importancia { ALTA, PADRAO, BAIXA, MINIMA }

/** Canal de notificação (spec §6). `id` é estável: o Android guarda os ajustes do usuário por ele. */
enum class Canal(val id: String, val nome: String, val importancia: Importancia) {
    CONFIRMA("confirma", "Confirmações", Importancia.ALTA),
    LEMBRETE("lembrete", "Lembretes", Importancia.ALTA),
    TAREFA("tarefa", "Tarefas", Importancia.PADRAO),
    MONITOR("monitor", "Monitores", Importancia.PADRAO),
    OPERACAO("operacao", "Operação", Importancia.PADRAO),
    NOTICIA("noticia", "Notícias", Importancia.BAIXA),
    MIDIA("midia", "Sessão de voz", Importancia.MINIMA),
    ESCUTA("escuta", "Escuta", Importancia.MINIMA),
    UPDATE("update", "Atualização do app", Importancia.PADRAO),
}

object Canais {
    private val porTipo = listOf(Canal.CONFIRMA, Canal.LEMBRETE, Canal.TAREFA, Canal.MONITOR, Canal.OPERACAO, Canal.NOTICIA)
        .associateBy { it.id }

    /** Canal do `tipo` do payload (Ayanami §15); tipo desconhecido (servidor mais novo) → `operacao`. */
    fun doTipo(tipo: String): Canal = porTipo[tipo] ?: Canal.OPERACAO

    /** Cria/atualiza todos os canais (idempotente; chamado antes de notificar). */
    fun criar(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java) ?: return
        nm.createNotificationChannels(Canal.entries.map { NotificationChannel(it.id, it.nome, it.importancia.android()) })
    }

    private fun Importancia.android(): Int = when (this) {
        Importancia.ALTA -> NotificationManager.IMPORTANCE_HIGH
        Importancia.PADRAO -> NotificationManager.IMPORTANCE_DEFAULT
        Importancia.BAIXA -> NotificationManager.IMPORTANCE_LOW
        Importancia.MINIMA -> NotificationManager.IMPORTANCE_MIN
    }
}
