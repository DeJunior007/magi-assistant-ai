package br.com.dekasis.condessa.ui

/**
 * URL do push → rota interna da spec §3.4 (puro). dono: A4.3.
 *
 * Aceita a URL inteira ou só o caminho (`/app/#/confirma/<ulid>`, `/app/#/tarefas/<id>`,
 * `#/noticias`; a Ayanami manda `#/feed` para notícias, `ayanami/push.py`). Qualquer outra → `telaA`.
 */
object RotaDeUrl {
    private val SEGMENTO = Regex("[A-Za-z0-9_-]{1,64}")

    fun de(url: String?): String {
        val frag = url?.substringAfter('#', missingDelimiterValue = "")?.trim().orEmpty()
        val partes = frag.removePrefix("/").substringBefore('?').split('/').filter { it.isNotEmpty() }
        return when {
            partes.size == 2 && partes[0] == "confirma" && SEGMENTO.matches(partes[1]) -> "confirma/${partes[1]}"
            partes.size == 2 && partes[0] == "tarefas" && SEGMENTO.matches(partes[1]) -> "tarefas/${partes[1]}"
            partes == listOf("tarefas") -> Rotas.TAREFAS
            partes == listOf("noticias") || partes == listOf("feed") -> Rotas.NOTICIAS
            else -> Rotas.TELA_A
        }
    }
}
