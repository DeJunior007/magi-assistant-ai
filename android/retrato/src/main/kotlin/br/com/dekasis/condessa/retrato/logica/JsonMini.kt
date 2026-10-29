package br.com.dekasis.condessa.retrato.logica

/**
 * Leitor JSON mínimo (objeto → `Map`, lista → `List`, número → `Double`, `true`/`false`/`null`),
 * para o `manifesto.json` sem puxar dependência no `:retrato`. Entrada malformada → [IllegalArgumentException].
 */
internal object JsonMini {
    fun ler(texto: String): Any? {
        val p = Leitor(texto)
        val v = p.valor()
        p.espacos()
        require(p.i == texto.length) { "JSON: lixo na posição ${p.i}" }
        return v
    }

    private class Leitor(val s: String) {
        var i = 0

        fun espacos() {
            while (i < s.length && s[i].isWhitespace()) i++
        }

        fun valor(): Any? {
            espacos()
            require(i < s.length) { "JSON: fim inesperado" }
            return when (val c = s[i]) {
                '{' -> objeto()
                '[' -> lista()
                '"' -> texto()
                't' -> literal("true", true)
                'f' -> literal("false", false)
                'n' -> literal("null", null)
                else -> if (c == '-' || c.isDigit()) numero() else throw IllegalArgumentException("JSON: '$c' em $i")
            }
        }

        private fun literal(p: String, v: Any?): Any? {
            require(s.startsWith(p, i)) { "JSON: literal inválido em $i" }
            i += p.length
            return v
        }

        private fun objeto(): Map<String, Any?> {
            val m = LinkedHashMap<String, Any?>()
            i++
            espacos()
            if (s.getOrNull(i) == '}') { i++; return m }
            while (true) {
                espacos()
                require(s.getOrNull(i) == '"') { "JSON: chave esperada em $i" }
                val k = texto()
                espacos()
                require(s.getOrNull(i) == ':') { "JSON: ':' esperado em $i" }
                i++
                m[k] = valor()
                espacos()
                when (s.getOrNull(i)) {
                    ',' -> i++
                    '}' -> { i++; return m }
                    else -> throw IllegalArgumentException("JSON: ',' ou '}' esperado em $i")
                }
            }
        }

        private fun lista(): List<Any?> {
            val l = ArrayList<Any?>()
            i++
            espacos()
            if (s.getOrNull(i) == ']') { i++; return l }
            while (true) {
                l.add(valor())
                espacos()
                when (s.getOrNull(i)) {
                    ',' -> i++
                    ']' -> { i++; return l }
                    else -> throw IllegalArgumentException("JSON: ',' ou ']' esperado em $i")
                }
            }
        }

        private fun texto(): String {
            val b = StringBuilder()
            i++
            while (true) {
                require(i < s.length) { "JSON: texto sem fim" }
                val c = s[i++]
                when (c) {
                    '"' -> return b.toString()
                    '\\' -> {
                        require(i < s.length) { "JSON: escape sem fim" }
                        when (val e = s[i++]) {
                            '"', '\\', '/' -> b.append(e)
                            'b' -> b.append('\b')
                            'f' -> b.append('\u000C')
                            'n' -> b.append('\n')
                            'r' -> b.append('\r')
                            't' -> b.append('\t')
                            'u' -> {
                                require(i + 4 <= s.length) { "JSON: \\u curto" }
                                b.append(s.substring(i, i + 4).toInt(16).toChar())
                                i += 4
                            }
                            else -> throw IllegalArgumentException("JSON: escape '\\$e'")
                        }
                    }
                    else -> b.append(c)
                }
            }
        }

        private fun numero(): Double {
            val ini = i
            if (s[i] == '-') i++
            while (i < s.length && (s[i].isDigit() || s[i] in ".eE+-")) i++
            return s.substring(ini, i).toDoubleOrNull() ?: throw IllegalArgumentException("JSON: número em $ini")
        }
    }
}
