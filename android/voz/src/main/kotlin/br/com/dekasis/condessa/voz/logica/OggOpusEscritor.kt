package br.com.dekasis.condessa.voz.logica

import java.io.ByteArrayOutputStream

/**
 * Escreve Ogg Opus em memória (DSC10, RFC 7845 + RFC 3533): página `OpusHead` (BOS), página
 * `OpusTags` e páginas de áudio com até [pacotesPorPagina] pacotes; a última leva EOS. Granule a
 * 48 kHz (amostras a 16 kHz × 3), `pre_skip` vindo do `csd-1` do `MediaCodec`. Teto de [tetoBytes]:
 * pacote que não cabe é recusado ([escrever] = false). [serial] vem de fora (rng injetado).
 */
class OggOpusEscritor(
    private val serial: Int,
    val preSkip: Int = PRE_SKIP_PADRAO,
    val taxaOriginal: Int = 16_000,
    val tetoBytes: Int = TETO_BYTES,
    private val pacotesPorPagina: Int = 50,
    private val vendedor: String = "condessa",
) {
    private val saida = ByteArrayOutputStream(16 * 1024)
    private val pendentes = ArrayList<ByteArray>()
    private var tamanhoPendente = 0
    private var sequencia = 0
    private var granule = 0L
    private var fechado = false

    /** Amostras a 48 kHz já escritas (granule do último pacote). */
    val granuleAtual: Long get() = granule

    init {
        escreverPagina(listOf(opusHead()), granule = 0, flags = BOS)
        escreverPagina(listOf(opusTags()), granule = 0, flags = 0)
    }

    /** Um pacote Opus com [amostras16k] amostras (320 = 20 ms). `false` = passou do teto. */
    fun escrever(pacote: ByteArray, amostras16k: Int): Boolean {
        check(!fechado) { "escritor já fechado" }
        require(pacote.isNotEmpty()) { "pacote Opus vazio" }
        val estimado = saida.size() + tamanhoPendente + pacote.size + CABECALHO + segmentos(pacote.size) +
            (pendentes.sumOf { segmentos(it.size) })
        if (estimado > tetoBytes) return false
        if (pendentes.size >= pacotesPorPagina ||
            pendentes.sumOf { segmentos(it.size) } + segmentos(pacote.size) > 255
        ) {
            esvaziar(fim = false)
        }
        pendentes += pacote
        tamanhoPendente += pacote.size
        granule += amostras16k.toLong() * 3
        return true
    }

    /** Fecha (última página com EOS) e devolve o arquivo. */
    fun fechar(): ByteArray {
        if (!fechado) {
            esvaziar(fim = true)
            fechado = true
        }
        return saida.toByteArray()
    }

    private fun esvaziar(fim: Boolean) {
        if (pendentes.isEmpty() && !fim) return
        escreverPagina(pendentes.toList(), granule, if (fim) EOS else 0)
        pendentes.clear()
        tamanhoPendente = 0
    }

    private fun escreverPagina(pacotes: List<ByteArray>, granule: Long, flags: Int) {
        val lacing = ByteArrayOutputStream()
        for (p in pacotes) {
            var resto = p.size
            while (resto >= 255) {
                lacing.write(255)
                resto -= 255
            }
            lacing.write(resto)
        }
        val tabela = lacing.toByteArray()
        check(tabela.size <= 255) { "página com segmentos demais" }
        val corpo = pacotes.sumOf { it.size }
        val pagina = ByteArray(CABECALHO + tabela.size + corpo)
        "OggS".toByteArray(Charsets.US_ASCII).copyInto(pagina, 0)
        pagina[4] = 0
        pagina[5] = flags.toByte()
        le(pagina, 6, granule, 8)
        le(pagina, 14, serial.toLong(), 4)
        le(pagina, 18, sequencia.toLong(), 4)
        sequencia++
        pagina[26] = tabela.size.toByte()
        tabela.copyInto(pagina, CABECALHO)
        var i = CABECALHO + tabela.size
        for (p in pacotes) {
            p.copyInto(pagina, i)
            i += p.size
        }
        le(pagina, 22, crc(pagina).toLong() and 0xFFFFFFFFL, 4)
        saida.write(pagina)
    }

    private fun opusHead(): ByteArray {
        val b = ByteArray(19)
        "OpusHead".toByteArray(Charsets.US_ASCII).copyInto(b, 0)
        b[8] = 1 // versão
        b[9] = 1 // canais
        le(b, 10, preSkip.toLong(), 2)
        le(b, 12, taxaOriginal.toLong(), 4)
        // ganho 0 (16..17), família de mapeamento 0 (18)
        return b
    }

    private fun opusTags(): ByteArray {
        val v = vendedor.toByteArray(Charsets.UTF_8)
        val b = ByteArray(8 + 4 + v.size + 4)
        "OpusTags".toByteArray(Charsets.US_ASCII).copyInto(b, 0)
        le(b, 8, v.size.toLong(), 4)
        v.copyInto(b, 12)
        // 0 comentários
        return b
    }

    companion object {
        /** `pre_skip` usual do libopus a 48 kHz (o real vem do `csd-1`). */
        const val PRE_SKIP_PADRAO = 312
        const val TETO_BYTES = 1 shl 20
        private const val CABECALHO = 27
        private const val BOS = 0x02
        private const val EOS = 0x04

        private val TABELA_CRC = IntArray(256) { n ->
            var r = n shl 24
            repeat(8) { r = if (r and 0x80000000.toInt() != 0) (r shl 1) xor 0x04C11DB7 else r shl 1 }
            r
        }

        /** CRC-32 do Ogg (polinômio 0x04C11DB7, sem reflexão, início 0), campo CRC zerado. */
        fun crc(pagina: ByteArray): Int {
            var c = 0
            for ((i, byte) in pagina.withIndex()) {
                val b = if (i in 22..25) 0 else byte.toInt() and 0xFF
                c = (c shl 8) xor TABELA_CRC[((c ushr 24) xor b) and 0xFF]
            }
            return c
        }

        /** `pre_skip` do `csd-1` do `MediaCodec` (8 bytes LE com o atraso em ns); `null` se não der. */
        fun preSkipDoCsd1(csd1: ByteArray): Int? {
            if (csd1.size < 8) return null
            var ns = 0L
            for (i in 7 downTo 0) ns = (ns shl 8) or (csd1[i].toLong() and 0xFF)
            if (ns < 0) return null
            return (ns * 48_000L / 1_000_000_000L).toInt()
        }

        private fun segmentos(n: Int) = n / 255 + 1

        private fun le(dst: ByteArray, off: Int, v: Long, n: Int) {
            for (i in 0 until n) dst[off + i] = (v ushr (8 * i)).toByte()
        }
    }
}
