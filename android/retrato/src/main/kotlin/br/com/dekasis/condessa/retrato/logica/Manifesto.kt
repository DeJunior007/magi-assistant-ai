package br.com.dekasis.condessa.retrato.logica

import java.io.File

/** Camada do retrato na ordem de pintura; `arq == null` = marcador (`olhos`/`boca`). */
data class Camada(val id: String, val arq: String?, val x: Int, val y: Int, val w: Int, val h: Int, val grupo: String)

/** Olho ou boca recortado na *bounding box*, já na escala do `lado`. */
data class Recorte(val arq: String, val x: Int, val y: Int, val w: Int, val h: Int)

/**
 * `manifesto.json` do pacote do retrato (spec §4.1). [arquivos] = caminho → sha256 (hex).
 * Caminho absoluto, com `\` ou com segmento `..` é recusado no [ler]. dono: A2.1.
 */
data class Manifesto(
    val versao: String,
    val arquivos: Map<String, String>,
    val lado: Int = 0,
    val base: Int = 1024,
    val camadas: List<Camada> = emptyList(),
    val olhos: Map<String, Recorte> = emptyMap(),
    val bocas: Map<String, Recorte> = emptyMap(),
) {
    companion object {
        /** Lê o JSON; versão ≠ 1, campo faltando ou caminho inseguro → [IllegalArgumentException]. */
        fun ler(json: String): Manifesto {
            val m = JsonMini.ler(json) as? Map<*, *> ?: throw IllegalArgumentException("manifesto: não é objeto")
            require((m["v"] as? Double) == 1.0) { "manifesto: v ≠ 1" }
            val lado = int(m, "lado")
            val camadas = (m["camadas"] as? List<*> ?: emptyList<Any?>()).map {
                val c = it as? Map<*, *> ?: throw IllegalArgumentException("manifesto: camada")
                val arq = (c["arq"] as? String)?.also(::caminhoSeguro)
                Camada(
                    id = c["id"] as? String ?: throw IllegalArgumentException("manifesto: camada sem id"),
                    arq = arq,
                    x = if (arq == null) 0 else int(c, "x"), y = if (arq == null) 0 else int(c, "y"),
                    w = if (arq == null) lado else int(c, "w"), h = if (arq == null) lado else int(c, "h"),
                    grupo = c["grupo"] as? String ?: "busto",
                )
            }
            val sha = (m["sha256"] as? Map<*, *> ?: emptyMap<String, Any?>()).entries.associate { (k, v) ->
                caminhoSeguro(k.toString())
                k.toString() to (v as? String ?: throw IllegalArgumentException("manifesto: sha256 de $k"))
            }
            return Manifesto(
                versao = m["versao"] as? String ?: throw IllegalArgumentException("manifesto: sem versao"),
                arquivos = sha,
                lado = lado,
                base = (m["base"] as? Double)?.toInt() ?: 1024,
                camadas = camadas,
                olhos = recortes(m["olhos"]),
                bocas = recortes(m["bocas"]),
            )
        }

        /** Caminho relativo à pasta do pacote, sem `..`, sem barra inicial e sem `\`. */
        fun caminhoSeguro(p: String): String {
            require(p.isNotEmpty() && !p.startsWith("/") && '\\' !in p && ':' !in p &&
                p.split('/').none { it == ".." || it.isEmpty() }) { "manifesto: caminho inseguro" }
            return p
        }

        private fun int(m: Map<*, *>, k: String): Int =
            (m[k] as? Double)?.toInt() ?: throw IllegalArgumentException("manifesto: sem $k")

        private fun recortes(v: Any?): Map<String, Recorte> =
            (v as? Map<*, *> ?: emptyMap<String, Any?>()).entries.associate { (k, r) ->
                val o = r as? Map<*, *> ?: throw IllegalArgumentException("manifesto: recorte $k")
                k.toString() to Recorte(
                    arq = caminhoSeguro(o["arq"] as? String ?: throw IllegalArgumentException("manifesto: arq de $k")),
                    x = int(o, "x"), y = int(o, "y"), w = int(o, "w"), h = int(o, "h"),
                )
            }
    }
}

data class RetratoPacote(val versao: String, val lado: Int, val manifesto: Manifesto, val dir: File)

enum class ResultadoRetrato { ATUAL, BAIXADO, SEM_ARTE, ERRO }

/** `RetratoCache` implementa (A2.2). */
interface RetratoFonte {
    /** null → placeholder (R1.5). */
    suspend fun atual(): RetratoPacote?
    suspend fun atualizar(permitirMovel: Boolean): ResultadoRetrato
}
