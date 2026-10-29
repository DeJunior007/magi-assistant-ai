package br.com.dekasis.condessa.voz.android

import android.media.MediaCodec
import android.media.MediaFormat
import br.com.dekasis.condessa.voz.logica.OggOpusEscritor
import java.nio.ByteOrder

/** PCM16 16 kHz → Ogg Opus em memória (spec §5.1). O teste do pipeline usa um falso. */
interface CodificadorTurno {
    /** Um bloco PCM16; `false` = teto de 1 MiB (a gravação deve acabar). */
    fun alimentar(pcm: ShortArray): Boolean

    /** Fecha e devolve o Ogg Opus. */
    fun fechar(): ByteArray

    /** Descarta sem gerar (curto/cancelado); nada fica guardado (R2.5). */
    fun descartar()
}

/**
 * `MediaCodec` `audio/opus` 24 kb/s, 16 kHz mono (quadros de 20 ms do codificador do sistema) →
 * [OggOpusEscritor]. O `pre_skip` vem do `csd-1` do formato de saída (atraso em ns, 8 bytes LE) ou,
 * no codificador C2 do AOSP, do buffer `CODEC_CONFIG` (`AOPUSHDR`/`AOPUSDLY`/`AOPUSPRL`), ver
 * [preSkipDaConfig]. dono: A3.2.
 */
class CodificadorOpus(
    private val serial: Int,
    bitrate: Int = BITRATE,
) : CodificadorTurno {
    private val codec: MediaCodec = MediaCodec.createEncoderByType(MIME)
    private val info = MediaCodec.BufferInfo()
    private var escritor: OggOpusEscritor? = null
    private var preSkip: Int? = null
    private var amostrasEnviadas = 0L
    private var cheio = false
    private var acabou = false

    init {
        val f = MediaFormat.createAudioFormat(MIME, TAXA, 1)
        f.setInteger(MediaFormat.KEY_BIT_RATE, bitrate)
        f.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 1280 * 2 * 2)
        try {
            codec.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE)
            codec.start()
        } catch (e: RuntimeException) {
            codec.release()
            throw e
        }
    }

    override fun alimentar(pcm: ShortArray): Boolean {
        if (acabou || cheio) return !cheio
        var off = 0
        while (off < pcm.size) {
            val i = codec.dequeueInputBuffer(ESPERA_US)
            if (i < 0) {
                drenar(false)
                continue
            }
            val buf = codec.getInputBuffer(i) ?: continue
            buf.clear()
            buf.order(ByteOrder.nativeOrder())
            val n = minOf(pcm.size - off, buf.remaining() / 2)
            buf.asShortBuffer().put(pcm, off, n)
            codec.queueInputBuffer(i, 0, n * 2, amostrasEnviadas * 1_000_000L / TAXA, 0)
            amostrasEnviadas += n
            off += n
        }
        drenar(false)
        return !cheio
    }

    override fun fechar(): ByteArray {
        if (!acabou) {
            var i = codec.dequeueInputBuffer(ESPERA_US)
            var tentativas = 0
            while (i < 0 && tentativas++ < MAX_ESPERAS) {
                drenar(false)
                i = codec.dequeueInputBuffer(ESPERA_US)
            }
            if (i >= 0) {
                codec.queueInputBuffer(i, 0, 0, amostrasEnviadas * 1_000_000L / TAXA, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                drenar(true)
            }
            liberar()
        }
        return (escritor ?: novoEscritor()).fechar()
    }

    override fun descartar() {
        if (!acabou) liberar()
        escritor = null
    }

    private fun liberar() {
        acabou = true
        try {
            codec.stop()
        } catch (_: IllegalStateException) {
        }
        codec.release()
    }

    private fun drenar(fim: Boolean) {
        var esperas = 0
        while (true) {
            val i = codec.dequeueOutputBuffer(info, if (fim) ESPERA_US else 0)
            when {
                i == MediaCodec.INFO_TRY_AGAIN_LATER -> if (!fim || ++esperas > MAX_ESPERAS) return
                i == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED -> lerFormato(codec.outputFormat)
                i >= 0 -> {
                    val buf = codec.getOutputBuffer(i)
                    val bytes = ByteArray(info.size)
                    if (buf != null && info.size > 0) {
                        buf.position(info.offset)
                        buf.get(bytes)
                    }
                    val flags = info.flags
                    codec.releaseOutputBuffer(i, false)
                    if (flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG != 0) {
                        if (preSkip == null) preSkip = preSkipDaConfig(bytes)
                    } else if (bytes.isNotEmpty() && !cheio) {
                        val w = escritor ?: novoEscritor()
                        if (!w.escrever(bytes, amostrasDoPacote(bytes))) cheio = true
                    }
                    if (flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) return
                }
            }
        }
    }

    private fun lerFormato(f: MediaFormat) {
        if (preSkip != null) return
        val csd1 = if (f.containsKey("csd-1")) f.getByteBuffer("csd-1") else null
        val csd0 = if (f.containsKey("csd-0")) f.getByteBuffer("csd-0") else null
        preSkip = csd1?.let { OggOpusEscritor.preSkipDoCsd1(bytesDe(it)) } ?: csd0?.let { preSkipDaConfig(bytesDe(it)) }
    }

    private fun bytesDe(b: java.nio.ByteBuffer): ByteArray {
        val d = b.duplicate()
        d.rewind()
        return ByteArray(d.remaining()).also { d.get(it) }
    }

    private fun novoEscritor(): OggOpusEscritor =
        OggOpusEscritor(serial, preSkip ?: OggOpusEscritor.PRE_SKIP_PADRAO).also { escritor = it }

    companion object {
        const val MIME = "audio/opus"
        const val TAXA = 16_000
        const val BITRATE = 24_000
        private const val ESPERA_US = 10_000L
        private const val MAX_ESPERAS = 100

        /**
         * `pre_skip` (amostras a 48 kHz) do que o codificador entrega como configuração: o blob do C2
         * do AOSP (`AOPUSHDR` + tamanho u64 LE + `OpusHead`, `AOPUSDLY` + 8 + atraso em ns u64 LE,
         * `AOPUSPRL` + 8 + pré-rolagem), um `OpusHead` puro (u16 LE no byte 10) ou o `csd-1` de 8
         * bytes (ns). `null` se não reconhecer. Puro.
         */
        fun preSkipDaConfig(cfg: ByteArray): Int? {
            if (comeca(cfg, 0, "AOPUSHDR")) {
                var p = 0
                var doHead: Int? = null
                while (p + 16 <= cfg.size) {
                    val marca = String(cfg, p, 8, Charsets.US_ASCII)
                    val n = u64(cfg, p + 8)
                    val ini = p + 16
                    if (n < 0 || ini + n > cfg.size) break
                    when (marca) {
                        "AOPUSDLY" -> if (n == 8L) return OggOpusEscritor.preSkipDoCsd1(cfg.copyOfRange(ini, ini + 8))
                        "AOPUSHDR" -> doHead = preSkipDoHead(cfg, ini, n.toInt())
                    }
                    p = ini + n.toInt()
                }
                return doHead
            }
            if (comeca(cfg, 0, "OpusHead")) return preSkipDoHead(cfg, 0, cfg.size)
            if (cfg.size == 8) return OggOpusEscritor.preSkipDoCsd1(cfg)
            return null
        }

        /**
         * Amostras a 16 kHz de um pacote Opus pelo TOC (RFC 6716 §3.1): duração do quadro pela
         * configuração × número de quadros (código 0–3). Pacote vazio → 0. Puro.
         */
        fun amostrasDoPacote(p: ByteArray): Int {
            if (p.isEmpty()) return 0
            val toc = p[0].toInt() and 0xFF
            val cfg = toc ushr 3
            val por48k = when {
                cfg < 12 -> intArrayOf(480, 960, 1920, 2880)[cfg and 3]
                cfg < 16 -> intArrayOf(480, 960)[cfg and 1]
                else -> intArrayOf(120, 240, 480, 960)[cfg and 3]
            }
            val quadros = when (toc and 3) {
                0 -> 1
                1, 2 -> 2
                else -> if (p.size > 1) p[1].toInt() and 0x3F else 0
            }
            return por48k * quadros / 3
        }

        private fun preSkipDoHead(b: ByteArray, ini: Int, n: Int): Int? {
            if (n < 12 || !comeca(b, ini, "OpusHead")) return null
            return (b[ini + 10].toInt() and 0xFF) or ((b[ini + 11].toInt() and 0xFF) shl 8)
        }

        private fun comeca(b: ByteArray, off: Int, s: String): Boolean =
            b.size >= off + s.length && s.indices.all { b[off + it] == s[it].code.toByte() }

        private fun u64(b: ByteArray, off: Int): Long {
            var v = 0L
            for (i in 7 downTo 0) v = (v shl 8) or (b[off + i].toLong() and 0xFF)
            return v
        }
    }
}
