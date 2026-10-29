package br.com.dekasis.condessa.voz.logica

/**
 * Modelo de wake word (A3.2: `WakeWordOnnx`). [processar] recebe PCM16 a 16 kHz (um bloco de 80 ms
 * ou a pré-rolagem inteira) e devolve a nota 0..1; [reiniciar] limpa a janela interna.
 */
interface DetectorWake {
    fun processar(bloco: ShortArray): Float
    fun reiniciar()
}

/** Uma ativação: melhor nota da sequência e o instante (relógio do chamador). */
data class Deteccao(val nota: Float, val instanteMs: Long)

/**
 * Decide a ativação a partir das notas do detector (spec §5.2, porta de `WakeSpotter` de
 * `magi/satellite/wake.py`). Ativa quando [paciencia] blocos seguidos têm nota ≥ [limiar]; depois
 * ignora o áudio por [recargaMs] e reinicia o detector. [portao] `null` desliga o portão de energia.
 * [limiar] pode mudar a qualquer momento (em `FALANDO` sobe para [LIMIAR_FALANDO]).
 */
class WakeSpotter(
    private val detector: DetectorWake,
    limiar: Float = LIMIAR,
    paciencia: Int = PACIENCIA,
    var recargaMs: Long = RECARGA_MS,
    var ligado: Boolean = true,
    private val portao: PortaoEnergia? = PortaoEnergia(),
) {
    var limiar: Float = validar(limiar)
        set(valor) {
            field = validar(valor)
        }

    var paciencia: Int = paciencia.coerceAtLeast(1)
        set(valor) {
            field = valor.coerceAtLeast(1)
        }

    var ultimaNota = 0f
        private set

    /** Blocos barrados pelo portão (diagnóstico). */
    val pulados: Int get() = portao?.pulados ?: 0

    private var sequencia = 0
    private var melhor = 0f
    private var mudoAte = Long.MIN_VALUE

    /** Processa um bloco de 80 ms; `agoraMs` monotônico. */
    fun alimentar(bloco: ShortArray, agoraMs: Long): Deteccao? {
        if (!ligado) return null
        if (portao != null) {
            val passagem = portao.passar(bloco, agoraMs)
            if (passagem == null) {
                ultimaNota = 0f
                sequencia = 0
                melhor = 0f
                return null
            }
            passagem.contexto?.let { detector.processar(it) }
        }
        val nota = detector.processar(bloco)
        ultimaNota = nota
        if (agoraMs < mudoAte) return null
        if (nota >= limiar) {
            sequencia++
            melhor = maxOf(melhor, nota)
        } else {
            sequencia = 0
            melhor = 0f
        }
        if (sequencia < paciencia) return null
        val nota0 = melhor
        sequencia = 0
        melhor = 0f
        mudoAte = agoraMs + recargaMs
        detector.reiniciar()
        return Deteccao(nota0, agoraMs)
    }

    /** Zera sequência, recarga, portão e detector (escuta religada). */
    fun reiniciar() {
        sequencia = 0
        melhor = 0f
        mudoAte = Long.MIN_VALUE
        ultimaNota = 0f
        portao?.reiniciar()
        detector.reiniciar()
    }

    private fun validar(v: Float): Float {
        require(v > 0f && v <= 1f) { "limiar do wake word fora de (0, 1]: $v" }
        return v
    }

    companion object {
        const val LIMIAR = 0.6f
        const val LIMIAR_FALANDO = 0.9f
        const val PACIENCIA = 3
        const val RECARGA_MS = 2000L
    }
}
