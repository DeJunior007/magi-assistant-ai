package br.com.dekasis.condessa.ui.noticias

import br.com.dekasis.condessa.rede.logica.Card
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.JsonAyanami
import br.com.dekasis.condessa.ui.gaveta.isoMs
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.serialization.builtins.ListSerializer

data class EstadoNoticias(
    val cards: List<Card> = emptyList(),
    val carregando: Boolean = false,
    /** Mostrando a cópia de `feed.json` (sem rede ainda). */
    val doCache: Boolean = false,
    val fim: Boolean = false,
    val aviso: String? = null,
)

/**
 * Notícias (R5.2): `GET /v1/feed` paginado por `antes=` (ts do último card), 1ª página em
 * `<pasta>/feed.json`, e `N` da pílula = cards com `ts` > última visita (`<pasta>/feed-visita.txt`).
 * [pasta] = `filesDir/cache`. dono: A4.3.
 */
class ControleNoticias(private val cliente: ClienteAyanami, private val pasta: File) {
    private val _estado = MutableStateFlow(EstadoNoticias())
    val estado: StateFlow<EstadoNoticias> = _estado.asStateFlow()

    private val arquivoCache get() = File(pasta, "feed.json")
    private val arquivoVisita get() = File(pasta, "feed-visita.txt")

    /** Ao abrir a tela: cache na hora, depois a 1ª página da rede; marca a visita. */
    suspend fun abrir() {
        val cache = lerCache()
        _estado.value = EstadoNoticias(cards = cache, carregando = true, doCache = cache.isNotEmpty())
        try {
            val cards = cliente.feed(null, PAGINA)
            gravarCache(cards)
            marcarVisita(cards)
            _estado.value = EstadoNoticias(cards = cards, fim = cards.size < PAGINA)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            marcarVisita(cache)
            _estado.update { it.copy(carregando = false, aviso = fraseDe(e)) }
        }
    }

    /** Rolagem: próxima página com `antes=` o `ts` do último card. */
    suspend fun mais() {
        val e = _estado.value
        if (e.carregando || e.fim || e.doCache) return
        val antes = e.cards.lastOrNull()?.ts ?: return
        _estado.update { it.copy(carregando = true) }
        try {
            val novos = cliente.feed(antes, PAGINA)
            _estado.update { it.copy(cards = it.cards + novos, carregando = false, fim = novos.size < PAGINA) }
        } catch (ex: CancellationException) {
            throw ex
        } catch (ex: Exception) {
            _estado.update { it.copy(carregando = false, aviso = fraseDe(ex)) }
        }
    }

    /** `N` da pílula "Notícias · N" (rede; falha → o que o cache diz). */
    suspend fun contarNovos(): Int {
        val cards = try {
            cliente.feed(null, PAGINA)
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            lerCache()
        }
        return novos(cards, lerVisita())
    }

    fun lerVisita(): String? = runCatching { arquivoVisita.readText().trim().ifEmpty { null } }.getOrNull()

    private fun marcarVisita(cards: List<Card>) {
        val maior = cards.maxByOrNull { isoMs(it.ts) ?: Long.MIN_VALUE }?.ts ?: return
        if (novos(listOf(cards.first { it.ts == maior }), lerVisita()) == 0) return
        runCatching {
            pasta.mkdirs()
            arquivoVisita.writeText(maior)
        }
    }

    private fun lerCache(): List<Card> = runCatching {
        JsonAyanami.decodeFromString(ListSerializer(Card.serializer()), arquivoCache.readText())
    }.getOrDefault(emptyList())

    private fun gravarCache(cards: List<Card>) {
        runCatching {
            pasta.mkdirs()
            val tmp = File(pasta, "feed.json.tmp")
            tmp.writeText(JsonAyanami.encodeToString(ListSerializer(Card.serializer()), cards))
            tmp.renameTo(arquivoCache)
        }
    }

    companion object {
        const val PAGINA = 30

        /** Cards com `ts` depois de [visita]; sem visita, todos contam. */
        fun novos(cards: List<Card>, visita: String?): Int {
            val v = isoMs(visita) ?: return if (visita == null) cards.size else 0
            return cards.count { (isoMs(it.ts) ?: Long.MIN_VALUE) > v }
        }

        private fun fraseDe(e: Exception) = (e as? ErroAyanami)?.frase ?: "Não consegui falar com a Ayanami."
    }
}
