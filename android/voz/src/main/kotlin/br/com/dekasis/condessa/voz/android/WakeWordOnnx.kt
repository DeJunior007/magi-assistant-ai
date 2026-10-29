package br.com.dekasis.condessa.voz.android

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtException
import ai.onnxruntime.OrtSession
import br.com.dekasis.condessa.voz.logica.DetectorWake
import br.com.dekasis.condessa.voz.logica.Nivel
import java.io.File
import java.nio.FloatBuffer

/** As três redes do openWakeWord (spec §5.2). O teste usa redes falsas; o ORT só roda no F.3. */
interface RedesWake : AutoCloseable {
    /** Áudio (int16 como float, sem normalizar) → quadros mel crus `[n][32]`. */
    fun mel(audio: FloatArray): Array<FloatArray>

    /** Janela `[76][32]` (mel já transformado) → embedding `[96]`. */
    fun embedding(janela: Array<FloatArray>): FloatArray

    /** `[16][96]` → nota 0..1. */
    fun nota(caracteristicas: Array<FloatArray>): Float

    override fun close() {}
}

/**
 * Janelas do openWakeWord em fluxo (porta de `AudioFeatures`/`Model.predict`): a cada 1280 amostras
 * calcula o mel com 480 amostras de contexto anterior, aplica `x/10 + 2`, guarda os últimos 76
 * quadros (começa com 1), tira 1 embedding da janela [76][32], guarda os últimos 16 e pede a nota.
 * Os 5 primeiros pedaços depois de [reiniciar] valem 0 (como o `prediction_buffer` < 5). Entrada de
 * qualquer tamanho: o resto (< 1280) espera o próximo bloco. Puro.
 */
class JanelaWake(private val redes: RedesWake) : DetectorWake {
    private var resto = ShortArray(0)
    private var contexto = ShortArray(CONTEXTO)
    private val mels = ArrayDeque<FloatArray>()
    private val feats = ArrayDeque<FloatArray>()
    private var pedacos = 0
    private var ultima = 0f

    init {
        reiniciar()
    }

    override fun processar(bloco: ShortArray): Float {
        val tudo = if (resto.isEmpty()) bloco else resto + bloco
        var p = 0
        while (tudo.size - p >= PEDACO) {
            ultima = pedaco(tudo, p)
            p += PEDACO
        }
        resto = tudo.copyOfRange(p, tudo.size)
        return ultima
    }

    override fun reiniciar() {
        resto = ShortArray(0)
        contexto = ShortArray(CONTEXTO)
        mels.clear()
        repeat(JANELA_MEL) { mels.addLast(FloatArray(N_MEL) { 1f }) }
        feats.clear()
        repeat(JANELA_FEATS) { feats.addLast(FloatArray(N_EMB)) }
        pedacos = 0
        ultima = 0f
    }

    private fun pedaco(pcm: ShortArray, ini: Int): Float {
        val audio = FloatArray(CONTEXTO + PEDACO)
        for (i in 0 until CONTEXTO) audio[i] = contexto[i].toFloat()
        for (i in 0 until PEDACO) audio[CONTEXTO + i] = pcm[ini + i].toFloat()
        contexto = pcm.copyOfRange(ini + PEDACO - CONTEXTO, ini + PEDACO)
        for (q in redes.mel(audio)) {
            mels.addLast(FloatArray(N_MEL) { i -> q[i] / 10f + 2f })
            if (mels.size > JANELA_MEL) mels.removeFirst()
        }
        feats.addLast(redes.embedding(mels.toTypedArray()))
        if (feats.size > JANELA_FEATS) feats.removeFirst()
        val nota = redes.nota(feats.toTypedArray())
        pedacos++
        return if (pedacos <= AQUECIMENTO) 0f else nota
    }

    companion object {
        const val PEDACO = Nivel.AMOSTRAS_BLOCO
        const val CONTEXTO = 160 * 3
        const val N_MEL = 32
        const val JANELA_MEL = 76
        const val N_EMB = 96
        const val JANELA_FEATS = 16
        const val AQUECIMENTO = 5
    }
}

/**
 * `melspectrogram.onnx` → `embedding_model.onnx` → `condessa.onnx` do `modelos.zip` (spec §5.2) no
 * ONNX Runtime: 1 thread intra/inter, `SEQUENTIAL`, sem NNAPI. [abrir] devolve `null` sem os três
 * arquivos (escuta desligada). dono: A3.2.
 */
class WakeWordOnnx private constructor(private val redes: RedesWake) :
    DetectorWake by JanelaWake(redes), AutoCloseable {

    override fun close() = redes.close()

    companion object {
        const val MEL = "melspectrogram.onnx"
        const val EMBEDDING = "embedding_model.onnx"
        const val MODELO = "condessa.onnx"

        fun abrir(dir: File, modelo: String = MODELO): WakeWordOnnx? {
            val arquivos = listOf(MEL, EMBEDDING, modelo).map { File(dir, it) }
            if (!arquivos.all { it.isFile }) return null
            return try {
                WakeWordOnnx(RedesOrt(arquivos[0], arquivos[1], arquivos[2]))
            } catch (_: OrtException) {
                null
            }
        }
    }
}

private class RedesOrt(mel: File, emb: File, modelo: File) : RedesWake {
    private val env = OrtEnvironment.getEnvironment()
    private val opcoes = OrtSession.SessionOptions().apply {
        setIntraOpNumThreads(1)
        setInterOpNumThreads(1)
        setExecutionMode(OrtSession.SessionOptions.ExecutionMode.SEQUENTIAL)
    }
    private val sMel = env.createSession(mel.path, opcoes)
    private val sEmb = env.createSession(emb.path, opcoes)
    private val sMod = env.createSession(modelo.path, opcoes)

    override fun mel(audio: FloatArray): Array<FloatArray> {
        val saida = rodar(sMel, audio, longArrayOf(1, audio.size.toLong()))
        return Array(saida.size / JanelaWake.N_MEL) { q ->
            saida.copyOfRange(q * JanelaWake.N_MEL, (q + 1) * JanelaWake.N_MEL)
        }
    }

    override fun embedding(janela: Array<FloatArray>): FloatArray {
        val plano = FloatArray(janela.size * JanelaWake.N_MEL)
        janela.forEachIndexed { i, q -> q.copyInto(plano, i * JanelaWake.N_MEL) }
        return rodar(sEmb, plano, longArrayOf(1, janela.size.toLong(), JanelaWake.N_MEL.toLong(), 1))
    }

    override fun nota(caracteristicas: Array<FloatArray>): Float {
        val plano = FloatArray(caracteristicas.size * JanelaWake.N_EMB)
        caracteristicas.forEachIndexed { i, f -> f.copyInto(plano, i * JanelaWake.N_EMB) }
        val saida = rodar(sMod, plano, longArrayOf(1, caracteristicas.size.toLong(), JanelaWake.N_EMB.toLong()))
        return saida.firstOrNull() ?: 0f
    }

    private fun rodar(s: OrtSession, dados: FloatArray, forma: LongArray): FloatArray {
        OnnxTensor.createTensor(env, FloatBuffer.wrap(dados), forma).use { t ->
            s.run(mapOf(s.inputNames.first() to t)).use { r ->
                val fb = (r.get(0) as OnnxTensor).floatBuffer
                return FloatArray(fb.remaining()).also { fb.get(it) }
            }
        }
    }

    override fun close() {
        sMel.close()
        sEmb.close()
        sMod.close()
        opcoes.close()
    }
}
