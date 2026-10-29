package br.com.dekasis.condessa.retrato.logica

import java.time.LocalTime
import java.util.Random
import kotlin.math.PI
import kotlin.math.sin

/** Nomes do `[states]` do `portrait.toml`. */
enum class EstadoRetrato { SLEEPING, IDLE, LISTENING, THINKING, SPEAKING;

    val nome: String get() = name.lowercase()
}

/** [dyRespiracao] em px da base 1024 (o `Pintor` multiplica por `lado/1024`). */
data class Quadro(val olhos: String, val boca: String, val dyRespiracao: Float, val acordada: Boolean)

/**
 * Porta pura de `hud/wired/portrait.py` (spec §4.3, design §3), subconjunto do MVP: agenda da
 * piscada (`Mascot._advance`), `_eye_target` e `mouth_id` sem olhar/reação/`shapes`, respiração.
 * O [rng] só é usado para a piscada (`uniform(3, 6)` = `a + (b - a) * nextDouble()`); o
 * `scripts/retrato_sequencia.py` replica a mesma conta (CA-M10). [hora] (0–23) decide a noite
 * (23h–7h). Não é thread-safe: chame de um só lugar (o laço de quadros). dono: A2.1.
 */
class Animador(
    private val cfg: PortraitToml,
    private val rng: Random,
    private val hora: () -> Int = { LocalTime.now().hour },
) {
    private var piscaEm = Double.NaN
    private var estadoAnt: EstadoRetrato? = null
    private var boca = "C1"
    private var bocaDesde = Double.NEGATIVE_INFINITY

    /** Se o último [quadro] estava piscando (a [Cadencia] usa para o fps). */
    internal var piscandoAgora = false
        private set

    fun quadro(estado: EstadoRetrato, nivel: Float, agoraS: Double): Quadro {
        val h = hora()
        val noite = h >= NOITE.first || h < NOITE.second
        val dormindo = estado == EstadoRetrato.SLEEPING && noite
        if (piscaEm.isNaN()) piscaEm = agoraS + uniforme()
        if (estado != estadoAnt) {
            if (estadoAnt != null && estado != EstadoRetrato.SLEEPING) piscaEm = maxOf(piscaEm, agoraS + 0.8)
            estadoAnt = estado
        }
        if (!dormindo) {
            while (agoraS >= piscaEm + BLINK_LEN) {
                piscaEm += uniforme()
                if (piscaEm + BLINK_LEN <= agoraS) piscaEm = agoraS + uniforme()
            }
        }
        val piscando = !dormindo && piscaEm <= agoraS && agoraS < piscaEm + BLINK_LEN
        piscandoAgora = piscando
        val st = cfg.estado(estado.nome)
        val olhos = when {
            dormindo -> (st.piscada ?: listOf("B15", "B15")).last()
            piscando -> {
                val p = st.piscada?.takeIf { it.size >= 2 } ?: listOf("B2", "B3")
                val t = (agoraS - piscaEm) / BLINK_LEN
                if (t >= 1.0 / 3 && t < 2.0 / 3) p[1] else p[0]
            }
            else -> st.olhos ?: "B1"
        }
        val bocaAgora = if (estado == EstadoRetrato.SPEAKING) {
            val quer = bocaFala(nivel)
            if (quer != boca && agoraS - bocaDesde >= MOUTH_HOLD) {
                boca = quer
                bocaDesde = agoraS
            }
            boca
        } else {
            st.boca ?: "C1"
        }
        val dy = if (!dormindo && cfg.breathPx > 0) cfg.breathPx * sin(2 * PI * agoraS / cfg.breathPeriod) else 0.0
        return Quadro(olhos, bocaAgora, dy.toFloat(), !dormindo)
    }

    /** 60 falando/piscando, 8 dormindo (à noite), 30 parada (spec §4.3). */
    fun fpsAlvo(estado: EstadoRetrato, piscando: Boolean): Int = when {
        estado == EstadoRetrato.SPEAKING || piscando -> FPS_RAPIDO
        estado == EstadoRetrato.SLEEPING && noite() -> FPS_DORMINDO
        else -> FPS_PARADA
    }

    private fun noite(): Boolean = hora().let { it >= NOITE.first || it < NOITE.second }

    private fun uniforme(): Double = BLINK_EVERY.first + (BLINK_EVERY.second - BLINK_EVERY.first) * rng.nextDouble()

    private fun bocaFala(nivel: Float): String {
        val lvl = nivel.coerceIn(0f, 1f)
        val i = if (lvl < MOUTH_LEVELS.first) 0 else if (lvl < MOUTH_LEVELS.second) 1 else 2
        val bocas = cfg.bocasFala
        return bocas[minOf(i, bocas.size - 1)]
    }

    companion object {
        /** `BLINK_EVERY` (s) do `mascot.py`. */
        val BLINK_EVERY = 3.0 to 6.0

        /** `BLINK_LEN` (s) do `mascot.py`. */
        const val BLINK_LEN = 0.12

        /** `MOUTH_LEVELS` do `portrait.py`, comparados em `Float` (nível no limiar → boca de cima). */
        val MOUTH_LEVELS = 0.18f to 0.72f

        /** `MOUTH_HOLD` (s) do `portrait.py`. */
        const val MOUTH_HOLD = 0.07

        /** Noite [início, fim) em horas: 23h–7h (spec §4.3). */
        val NOITE = 23 to 7
        const val FPS_RAPIDO = 60
        const val FPS_PARADA = 30
        const val FPS_DORMINDO = 8
    }
}
