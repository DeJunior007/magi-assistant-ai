package br.com.dekasis.condessa.update

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings

/** PODE instalar; PEDIR (uma vez, com explicação); RECUSADA → faixa nos Ajustes + botão (spec §7). */
enum class EstadoPermissao { PODE, PEDIR, RECUSADA }

/**
 * `canRequestPackageInstalls()` + "já pedi uma vez" (SharedPreferences `update`). A tela (A4.x) mostra
 * [EXPLICACAO] em PEDIR, chama [marcarPedido] e abre [intentAjustes]. dono: A5.1.
 */
object PermissaoInstalar {
    const val EXPLICACAO = "Para se atualizar sozinha, a Condessa precisa poder instalar apps. " +
        "Ela só instala versões assinadas com a mesma chave, vindas da Ayanami."
    const val FAIXA_AJUSTES = "Atualização disponível — permita instalar apps para atualizar."

    fun estado(pode: Boolean, jaPediu: Boolean): EstadoPermissao = when {
        pode -> EstadoPermissao.PODE
        jaPediu -> EstadoPermissao.RECUSADA
        else -> EstadoPermissao.PEDIR
    }

    fun pode(context: Context): Boolean = context.packageManager.canRequestPackageInstalls()

    fun estado(context: Context): EstadoPermissao = estado(pode(context), prefs(context).getBoolean(PEDIU, false))

    fun marcarPedido(context: Context) = prefs(context).edit().putBoolean(PEDIU, true).apply()

    fun intentAjustes(context: Context): Intent =
        Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${context.packageName}"))

    private fun prefs(context: Context) = context.getSharedPreferences("update", Context.MODE_PRIVATE)

    private const val PEDIU = "pediu_permissao_instalar"
}
