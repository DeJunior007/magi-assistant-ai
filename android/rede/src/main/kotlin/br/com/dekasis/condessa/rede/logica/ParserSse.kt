package br.com.dekasis.condessa.rede.logica

import kotlinx.coroutines.flow.Flow

/** Um evento SSE despachado; [id] = `id:` deste bloco (ou `null`). */
data class EventoSse(val nome: String, val id: String?, val dados: String)

/** `SseCliente` implementa; reconecta 1→30 s com `Last-Event-ID`. dono: A1.2. */
interface FonteEventos {
    fun eventos(ultimoId: String?): Flow<EventoSse>
}

/**
 * Parser de `text/event-stream` linha a linha (WHATWG, o que a Ayanami usa): `event:`, `id:`,
 * `data:` multilinha (juntadas com `\n`), comentários `:`, `retry:` só com dígitos; linha vazia
 * despacha; bloco sem `data` não vira evento. Puro, sem I/O. dono: A1.2.
 */
class ParserSse {
    /** Último `id:` visto (persiste entre eventos): vai no `Last-Event-ID` da reconexão. */
    var ultimoId: String? = null
        private set

    /** Último `retry:` em ms (informativo: o `SseCliente` usa a escada 1→30 s da spec §5.3). */
    var retryMs: Long? = null
        private set

    private var nome: String? = null
    private var idBloco: String? = null
    private val dados = StringBuilder()
    private var temDados = false

    /** Uma linha sem o terminador; devolve o evento quando a linha é vazia e o bloco tem `data`. */
    fun linha(l: String): EventoSse? {
        if (l.isEmpty()) return despachar()
        if (l[0] == ':') return null
        val i = l.indexOf(':')
        val campo = if (i < 0) l else l.substring(0, i)
        var valor = if (i < 0) "" else l.substring(i + 1)
        if (valor.startsWith(' ')) valor = valor.substring(1)
        when (campo) {
            "event" -> nome = valor
            "data" -> {
                if (temDados) dados.append('\n')
                dados.append(valor)
                temDados = true
            }
            "id" -> if ('\u0000' !in valor) {
                idBloco = valor
                ultimoId = valor.ifEmpty { null }
            }
            "retry" -> if (valor.isNotEmpty() && valor.all { it in '0'..'9' }) retryMs = valor.toLongOrNull()
        }
        return null
    }

    /** Texto cru (qualquer terminador `\r\n`, `\n`, `\r`); só devolve eventos completos. */
    fun alimentar(texto: String): List<EventoSse> {
        val saida = ArrayList<EventoSse>()
        pendente.append(texto)
        var inicio = 0
        var i = 0
        while (i < pendente.length) {
            val c = pendente[i]
            if (c == '\n' || c == '\r') {
                // `\r` no fim do pedaço pode ser metade de um `\r\n`: espera o próximo
                if (c == '\r' && i + 1 == pendente.length) break
                linha(pendente.substring(inicio, i))?.let(saida::add)
                if (c == '\r' && pendente[i + 1] == '\n') i++
                inicio = i + 1
            }
            i++
        }
        pendente.delete(0, inicio)
        return saida
    }

    private val pendente = StringBuilder()

    /** Fim do fluxo: bloco incompleto é descartado (WHATWG). */
    fun reiniciar() {
        nome = null
        idBloco = null
        dados.setLength(0)
        temDados = false
        pendente.setLength(0)
    }

    private fun despachar(): EventoSse? {
        val ev = if (temDados) EventoSse(nome?.ifEmpty { null } ?: "message", idBloco?.ifEmpty { null }, dados.toString()) else null
        nome = null
        idBloco = null
        dados.setLength(0)
        temDados = false
        return ev
    }
}
