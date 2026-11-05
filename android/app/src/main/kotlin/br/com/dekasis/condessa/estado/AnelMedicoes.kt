package br.com.dekasis.condessa.estado

import kotlin.math.ceil

/** Marcos de latência do design §11. */
enum class Marco(val rotulo: String) {
    SOLTAR("t_soltar"),
    ACEITO("t_202"),
    TEXTO("t_turno_texto"),
    AUDIO("t_1o_audio"),
}

data class Medicao(val turno: String, val marco: Marco, val tMs: Long)

/** Milissegundos desde `t_soltar`, sobre [n] turnos. */
data class Percentis(val p50: Long, val p90: Long, val n: Int)

/**
 * Log local de latência (design §11): anel em memória, só turno + marco + hora, nunca texto nem token.
 * A tela Diagnóstico lê [linhas] e [percentis]. dono: A4.1.
 */
class AnelMedicoes(private val capacidade: Int = 200) {
    private val anel = ArrayDeque<Medicao>()

    @Synchronized
    fun registrar(turno: String, marco: Marco, tMs: Long) {
        if (anel.size == capacidade) anel.removeFirst()
        anel.addLast(Medicao(turno, marco, tMs))
    }

    @Synchronized
    fun medicoes(): List<Medicao> = anel.toList()

    fun linhas(): List<String> = medicoes().map { "${it.turno} ${it.marco.rotulo} ${it.tMs}" }

    /** `null` sem nenhum turno que tenha [marco] e `t_soltar` ainda no anel. */
    fun percentis(marco: Marco): Percentis? {
        val porTurno = medicoes().groupBy { it.turno }
        val deltas = porTurno.values.mapNotNull { linhas ->
            val inicio = linhas.firstOrNull { it.marco == Marco.SOLTAR } ?: return@mapNotNull null
            linhas.firstOrNull { it.marco == marco }?.let { it.tMs - inicio.tMs }
        }.sorted()
        if (deltas.isEmpty()) return null
        return Percentis(posto(deltas, 0.5), posto(deltas, 0.9), deltas.size)
    }

    private fun posto(ordenados: List<Long>, p: Double): Long =
        ordenados[(ceil(p * ordenados.size).toInt() - 1).coerceAtLeast(0)]
}
