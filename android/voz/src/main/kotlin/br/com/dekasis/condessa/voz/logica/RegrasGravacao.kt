package br.com.dekasis.condessa.voz.logica

/** Por que a gravação de um turno acabou. */
enum class FimGravacao {
    /** Soltou o botão (`SEGURAR`). */
    SOLTOU,

    /** [VadEnergia]: silêncio depois de fala. */
    SILENCIO,

    /** Teto de duração ([RegrasGravacao.maximoMs]): solta sozinho. */
    LIMITE,

    /** Ninguém falou em [RegrasGravacao.semFalaMs] depois de wake/BT: cancela. */
    SEM_FALA,

    /** Cancelado pelo app. */
    CANCELADO,
}

/**
 * Regras de uma gravação de turno (spec §5.1, R2.5): começa em [inicioMs]; acaba ao soltar, no
 * silêncio de 800 ms depois de fala, em 15 s, ou — só sem as mãos (wake/BT, qualquer [Gatilho] que
 * não seja `SEGURAR`) — em 5 s sem fala. Áudio com menos de 400 ms, cancelado ou sem fala é
 * descartado ([aproveitar] = false → `gravarTurno` devolve `null`). Relógio injetado.
 */
class RegrasGravacao(
    val gatilho: Gatilho,
    val inicioMs: Long,
    private val vad: VadEnergia = VadEnergia(),
    val minimoMs: Long = MINIMO_MS,
    val maximoMs: Long = MAXIMO_MS,
    val semFalaMs: Long = SEM_FALA_MS,
) {
    /** Sem as mãos: vale o fim por silêncio e o "5 s sem fala". */
    val semMaos: Boolean get() = gatilho != Gatilho.SEGURAR

    /** Já terminou (e por quê). */
    var fim: FimGravacao? = null
        private set

    private var fimMs = inicioMs

    /** Um bloco gravado em `agoraMs`; devolve o fim, se a gravação acabou neste bloco. */
    fun bloco(pcm: ShortArray, agoraMs: Long): FimGravacao? {
        fim?.let { return it }
        val silencio = vad.alimentar(pcm, agoraMs)
        val decorrido = agoraMs - inicioMs
        val novo = when {
            semMaos && silencio -> FimGravacao.SILENCIO
            decorrido >= maximoMs -> FimGravacao.LIMITE
            semMaos && !vad.houveFala && decorrido >= semFalaMs -> FimGravacao.SEM_FALA
            else -> null
        }
        if (novo != null) encerrar(novo, agoraMs)
        return novo
    }

    /** Soltou o botão. */
    fun soltar(agoraMs: Long): FimGravacao = encerrar(FimGravacao.SOLTOU, agoraMs)

    fun cancelar(agoraMs: Long): FimGravacao = encerrar(FimGravacao.CANCELADO, agoraMs)

    /** Duração gravada até o fim (ou até `agoraMs`, se ainda gravando). */
    fun duracaoMs(agoraMs: Long): Long = (if (fim != null) fimMs else agoraMs) - inicioMs

    /** O áudio vai para a Ayanami? Falso → `gravarTurno` devolve `null`. */
    fun aproveitar(): Boolean {
        val f = fim ?: return false
        if (f == FimGravacao.CANCELADO || f == FimGravacao.SEM_FALA) return false
        return fimMs - inicioMs >= minimoMs
    }

    private fun encerrar(motivo: FimGravacao, agoraMs: Long): FimGravacao {
        fim?.let { return it }
        fim = motivo
        fimMs = agoraMs
        return motivo
    }

    companion object {
        const val MINIMO_MS = 400L
        const val MAXIMO_MS = 15_000L
        const val SEM_FALA_MS = 5_000L
    }
}
