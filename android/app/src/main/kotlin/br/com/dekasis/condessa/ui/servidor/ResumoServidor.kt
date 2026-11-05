package br.com.dekasis.condessa.ui.servidor

import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.Saude
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull

enum class Nivel { OK, AVISO, ERRO, NEUTRO }

data class LinhaServidor(val rotulo: String, val valor: String, val nivel: Nivel = Nivel.NEUTRO)

data class EstadoServidor(
    val carregando: Boolean = true,
    val linhas: List<LinhaServidor> = emptyList(),
    val resumo: String? = null,
    val aviso: String? = null,
)

/**
 * Servidor (R5.4): `GET /v1/servidor` (dict do vigia, `ayanami/servidor.py`) + resumo de `/saude`.
 * Leitura defensiva: campo ausente some da lista. dono: A4.3.
 */
class ControleServidor(private val cliente: ClienteAyanami) {
    private val _estado = MutableStateFlow(EstadoServidor())
    val estado: StateFlow<EstadoServidor> = _estado.asStateFlow()

    suspend fun carregar() {
        _estado.value = _estado.value.copy(carregando = true)
        val avisos = ArrayList<String>()
        val serv = tentar(avisos) { cliente.servidor() }
        val saude = tentar(avisos) { cliente.saude() }
        _estado.value = EstadoServidor(
            carregando = false,
            linhas = linhas(serv, saude),
            resumo = serv?.texto("resumo"),
            aviso = avisos.firstOrNull(),
        )
    }

    private suspend fun <T> tentar(avisos: MutableList<String>, bloco: suspend () -> T): T? = try {
        bloco()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        avisos += (e as? ErroAyanami)?.frase ?: "Não consegui falar com a Ayanami."
        null
    }

    companion object {
        fun linhas(s: JsonObject?, saude: Saude?): List<LinhaServidor> {
            val l = ArrayList<LinhaServidor>()
            s?.texto("estado")?.let { est ->
                val nivel = when (est) {
                    "ok" -> Nivel.OK
                    "velho" -> Nivel.AVISO
                    else -> Nivel.ERRO
                }
                l += LinhaServidor("Leitura", est, nivel)
            }
            s?.obj("cpu")?.let { cpu ->
                val partes = cpu.entries.mapNotNull { (g, v) -> (v as? JsonObject)?.num("uso")?.let { "$g ${pct(it)}" } }
                if (partes.isNotEmpty()) l += LinhaServidor("CPU", partes.joinToString(" · "))
            }
            s?.obj("ram")?.let { r ->
                val total = r.num("total_gib")
                val disp = r.num("disponivel_gib")
                if (total != null && disp != null) l += LinhaServidor("RAM", "${gib(total - disp)} de ${gib(total)} em uso")
            }
            s?.obj("disco")?.let { d ->
                val total = d.num("total_gib")
                val livre = d.num("livre_gib")
                if (total != null && livre != null) {
                    val nivel = if (total > 0 && livre / total < 0.15) Nivel.AVISO else Nivel.NEUTRO
                    l += LinhaServidor("Disco", "${gib(livre)} livres de ${gib(total)}", nivel)
                }
            }
            when (val mc = s?.get("minecraft")) {
                is JsonObject -> {
                    val status = mc.texto("status") ?: "?"
                    val no = status == "running" || status == "no_ar" || status == "online"
                    val jog = mc.num("jogadores")?.toInt()
                    val max = mc.num("max_jogadores")?.toInt()
                    val partes = listOfNotNull(
                        if (no) "no ar" else status,
                        jog?.let { j -> if (max != null) "$j/$max jogadores" else "$j jogadores" },
                        mc.num("tps")?.let { "TPS ${"%.1f".format(java.util.Locale.ROOT, it)}" },
                    )
                    l += LinhaServidor("Minecraft", partes.joinToString(" · "), if (no) Nivel.OK else Nivel.AVISO)
                }
                is JsonPrimitive -> mc.contentOrNull?.let { l += LinhaServidor("Minecraft", it, Nivel.NEUTRO) }
                else -> Unit
            }
            (s?.get("alertas") as? JsonArray)?.mapNotNull { (it as? JsonPrimitive)?.contentOrNull }?.let { a ->
                l += if (a.isEmpty()) LinhaServidor("Alertas", "nenhum", Nivel.OK) else LinhaServidor("Alertas", a.joinToString(", "), Nivel.ERRO)
            }
            if (saude != null) {
                l += LinhaServidor("Ayanami", if (saude.ok) "ok" else "com problema", if (saude.ok) Nivel.OK else Nivel.ERRO)
                val todo = saude.fila.values.sumOf { it.todo }
                val doing = saude.fila.values.sumOf { it.doing }
                val falhas = saude.fila.values.sumOf { it.falhas24h }
                l += LinhaServidor("Fila", "$todo esperando · $doing rodando · $falhas falhas em 24 h", if (falhas > 0) Nivel.AVISO else Nivel.NEUTRO)
                val o = saude.online
                l += LinhaServidor(
                    "Online",
                    listOf("PC ${simNao(o.pc)}", "casa ${simNao(o.casa)}", "${o.celulares} celular(es)").joinToString(" · "),
                )
            }
            return l
        }

        private fun simNao(b: Boolean) = if (b) "sim" else "não"
        private fun pct(v: Double) = "${Math.round(v)}%"
        private fun gib(v: Double) = "${"%.1f".format(java.util.Locale.ROOT, v)} GiB"
    }
}

private fun JsonObject.obj(k: String): JsonObject? = this[k] as? JsonObject
internal fun JsonObject.texto(k: String): String? = (this[k] as? JsonPrimitive)?.takeIf { it.isString }?.content
private fun JsonObject.num(k: String): Double? = (this[k] as? JsonPrimitive)?.takeIf { !it.isString && it.booleanOrNull == null }?.doubleOrNull

