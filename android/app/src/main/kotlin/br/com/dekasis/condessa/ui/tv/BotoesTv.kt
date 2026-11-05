package br.com.dekasis.condessa.ui.tv

import br.com.dekasis.condessa.rede.logica.AcaoPedido
import br.com.dekasis.condessa.rede.logica.AppInfo
import br.com.dekasis.condessa.rede.logica.EstadoTv
import br.com.dekasis.condessa.rede.logica.TvInfo
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

enum class GrupoTv { ENERGIA, VOLUME, CANAL, ENTRADAS, APPS, DPAD }

/**
 * Um botão do controle (R4.2), igual ao `botoesDaTv` do PWA (`ayanami/pwa/telas/tv.js`).
 * [perigosa] = 2º toque em 3 s; [repete] = segurar repete a cada 200 ms. dono: A4.3.
 */
data class BotaoTv(
    val chave: String,
    val rotulo: String,
    val grupo: GrupoTv,
    val perigosa: Boolean = false,
    val repete: Boolean = false,
    val fazer: (EstadoTv?) -> AcaoPedido,
)

fun pedidoTv(intent: String, slots: Map<String, String> = emptyMap(), args: Map<String, Any> = emptyMap(), confirmed: Boolean = false) =
    AcaoPedido(
        intent = intent,
        slots = slots.map { (k, v) -> listOf(k, v) },
        confirmed = confirmed,
        args = JsonObject(args.mapValues { (_, v) -> if (v is Number) JsonPrimitive(v) else JsonPrimitive(v.toString()) }),
    )

private val DPAD = listOf(
    "up" to "▲", "left" to "◀", "ok" to "OK", "right" to "▶", "down" to "▼",
    "back" to "Voltar", "home" to "Início", "play_pause" to "Play/Pausa",
)

private fun rotuloEntrada(e: String): String =
    Regex("^hdmi(\\d)$").find(e)?.let { "HDMI ${it.groupValues[1]}" } ?: when (e) {
        "tv" -> "TV"
        "av" -> "AV"
        else -> e
    }

/** Botões **só** das `caps` da [tv] (CA-M8). `text` vira o campo "digitar" da tela, fora desta lista. */
fun botoesDaTv(tv: TvInfo, catalogo: List<AppInfo> = emptyList()): List<BotaoTv> {
    val caps = tv.caps.toSet()
    val b = ArrayList<BotaoTv>()
    fun fixo(p: AcaoPedido): (EstadoTv?) -> AcaoPedido = { p }
    if ("power_on" in caps) b += BotaoTv("power_on", "Ligar", GrupoTv.ENERGIA, fazer = fixo(pedidoTv("tv.power_on")))
    if ("power_off" in caps) {
        b += BotaoTv("power_off", "Desligar", GrupoTv.ENERGIA, perigosa = true, fazer = fixo(pedidoTv("tv.power_off", confirmed = true)))
    }
    if ("vol_step" in caps) {
        b += BotaoTv(VOL_MENOS, "Vol −", GrupoTv.VOLUME, repete = true, fazer = fixo(pedidoTv("tv.volume", mapOf("volume" to "-1"))))
        b += BotaoTv(VOL_MAIS, "Vol +", GrupoTv.VOLUME, repete = true, fazer = fixo(pedidoTv("tv.volume", mapOf("volume" to "+1"))))
    }
    if ("mute" in caps) b += BotaoTv("mute", "Mudo", GrupoTv.VOLUME) { e -> pedidoTv(if (e?.mudo == true) "tv.unmute" else "tv.mute") }
    if ("channel" in caps) {
        b += BotaoTv("ch_down", "Canal −", GrupoTv.CANAL, fazer = fixo(pedidoTv("tv.channel", args = mapOf("step" to -1))))
        b += BotaoTv("ch_up", "Canal +", GrupoTv.CANAL, fazer = fixo(pedidoTv("tv.channel", args = mapOf("step" to 1))))
    }
    if ("input" in caps) {
        tv.entradas.forEach { e -> b += BotaoTv("input:$e", rotuloEntrada(e), GrupoTv.ENTRADAS, fazer = fixo(pedidoTv("tv.input", mapOf("input" to e)))) }
    }
    if ("app" in caps) {
        val nomes = catalogo.associate { it.id to it.nome }
        tv.apps.forEach { id -> b += BotaoTv("app:$id", nomes[id] ?: id, GrupoTv.APPS, fazer = fixo(pedidoTv("tv.app", mapOf("app" to id)))) }
    }
    if ("key" in caps) DPAD.forEach { (k, r) -> b += BotaoTv("key:$k", r, GrupoTv.DPAD, fazer = fixo(pedidoTv("tv.key", args = mapOf("key" to k)))) }
    return b
}

/** `tv.text` com o que o Pedro digitou (cap `text`). */
fun pedidoTexto(texto: String) = pedidoTv("tv.text", args = mapOf("texto" to texto))

const val VOL_MAIS = "vol_up"
const val VOL_MENOS = "vol_down"

/** `KeyEvent.KEYCODE_VOLUME_UP/DOWN` (R4.5) → chave do botão; outra tecla → `null`. */
fun chaveDaTecla(keyCode: Int): String? = when (keyCode) {
    KEYCODE_VOLUME_UP -> VOL_MAIS
    KEYCODE_VOLUME_DOWN -> VOL_MENOS
    else -> null
}

// Valores de `android.view.KeyEvent` (fixos na API); aqui para o teste JVM não depender do `android.jar`.
const val KEYCODE_VOLUME_UP = 24
const val KEYCODE_VOLUME_DOWN = 25
