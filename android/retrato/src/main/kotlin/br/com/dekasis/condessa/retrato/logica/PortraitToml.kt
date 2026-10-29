package br.com.dekasis.condessa.retrato.logica

/** Olho/boca/piscada de um estado do `[states]` (`eyes`, `mouth`, `blink`). */
data class EstadoToml(val olhos: String?, val boca: String?, val piscada: List<String>?)

/**
 * Subconjunto do `portrait.toml` que o app lê (spec §4.1): `[states]` (`[states.<nome>]` ou tabela
 * em linha), `[speech] mouths`, `breath_px`, `breath_period`. O resto do arquivo é ignorado.
 * Sintaxe aceita: comentários `#`, cabeçalhos `[a]`/`[a.b]`, `chave = valor` com texto (`"…"`/`'…'`),
 * número, `true`/`false`, lista de uma linha e tabela em linha `{ k = v, … }`. dono: A2.1.
 */
class PortraitToml(val texto: String) {
    val estados: Map<String, EstadoToml>
    val bocasFala: List<String>
    val breathPx: Double
    val breathPeriod: Double

    init {
        val raiz = lerToml(texto)
        val st = raiz["states"] as? Map<*, *> ?: emptyMap<String, Any?>()
        estados = st.entries.mapNotNull { (k, v) ->
            val m = v as? Map<*, *> ?: return@mapNotNull null
            k.toString() to EstadoToml(
                olhos = m["eyes"] as? String,
                boca = m["mouth"] as? String,
                piscada = (m["blink"] as? List<*>)?.map { it.toString() }?.takeIf { it.isNotEmpty() },
            )
        }.toMap()
        val fala = (raiz["speech"] as? Map<*, *>)?.get("mouths") as? List<*>
        bocasFala = fala?.map { it.toString() }?.takeIf { it.isNotEmpty() } ?: listOf("C1", "C2", "C3")
        breathPx = (raiz["breath_px"] as? Number)?.toDouble() ?: 2.0
        breathPeriod = (raiz["breath_period"] as? Number)?.toDouble()?.takeIf { it > 0 } ?: 4.5
    }

    /** Config do estado (nome do `[states]`); ausente → padrões (B1/C1, piscada B2/B3). */
    fun estado(nome: String): EstadoToml = estados[nome] ?: EstadoToml(null, null, null)

    private companion object {
        fun lerToml(texto: String): Map<String, Any?> {
            val raiz = LinkedHashMap<String, Any?>()
            var atual: MutableMap<String, Any?> = raiz
            for ((n, bruta) in texto.lines().withIndex()) {
                val linha = semComentario(bruta).trim()
                if (linha.isEmpty()) continue
                if (linha.startsWith("[")) {
                    require(linha.endsWith("]") && !linha.startsWith("[[")) { "toml: cabeçalho na linha ${n + 1}" }
                    atual = raiz
                    for (parte in linha.substring(1, linha.length - 1).split('.')) {
                        @Suppress("UNCHECKED_CAST")
                        atual = atual.getOrPut(parte.trim().trim('"')) { LinkedHashMap<String, Any?>() }
                            as MutableMap<String, Any?>
                    }
                    continue
                }
                val eq = linha.indexOf('=')
                require(eq > 0) { "toml: '=' esperado na linha ${n + 1}" }
                val l = LeitorValor(linha, eq + 1)
                atual[linha.substring(0, eq).trim().trim('"')] = l.valor()
            }
            return raiz
        }

        fun semComentario(s: String): String {
            var aspas: Char? = null
            for ((i, c) in s.withIndex()) {
                when {
                    aspas != null -> if (c == aspas) aspas = null
                    c == '"' || c == '\'' -> aspas = c
                    c == '#' -> return s.substring(0, i)
                }
            }
            return s
        }
    }

    private class LeitorValor(val s: String, var i: Int) {
        private fun espacos() {
            while (i < s.length && s[i].isWhitespace()) i++
        }

        fun valor(): Any? {
            espacos()
            require(i < s.length) { "toml: valor ausente" }
            return when (val c = s[i]) {
                '"', '\'' -> {
                    val fim = s.indexOf(c, i + 1)
                    require(fim > i) { "toml: texto sem fim" }
                    s.substring(i + 1, fim).also { i = fim + 1 }
                }
                '[' -> {
                    i++
                    val l = ArrayList<Any?>()
                    while (true) {
                        espacos()
                        if (s.getOrNull(i) == ']') { i++; break }
                        l.add(valor())
                        espacos()
                        if (s.getOrNull(i) == ',') i++
                    }
                    l
                }
                '{' -> {
                    i++
                    val m = LinkedHashMap<String, Any?>()
                    while (true) {
                        espacos()
                        if (s.getOrNull(i) == '}') { i++; break }
                        val eq = s.indexOf('=', i)
                        require(eq > i) { "toml: tabela em linha" }
                        val k = s.substring(i, eq).trim().trim('"')
                        i = eq + 1
                        m[k] = valor()
                        espacos()
                        if (s.getOrNull(i) == ',') i++
                    }
                    m
                }
                else -> {
                    val ini = i
                    while (i < s.length && s[i] !in ",]}" && !s[i].isWhitespace()) i++
                    when (val tok = s.substring(ini, i).replace("_", "")) {
                        "true" -> true
                        "false" -> false
                        else -> tok.toDoubleOrNull() ?: throw IllegalArgumentException("toml: valor '$tok'")
                    }
                }
            }
        }
    }
}
