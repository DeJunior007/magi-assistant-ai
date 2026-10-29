package br.com.dekasis.condessa.retrato.android

import android.graphics.ImageDecoder
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import br.com.dekasis.condessa.retrato.logica.Animador
import br.com.dekasis.condessa.retrato.logica.Cadencia
import br.com.dekasis.condessa.retrato.logica.EstadoRetrato
import br.com.dekasis.condessa.retrato.logica.Quadro
import br.com.dekasis.condessa.retrato.logica.RetratoPacote
import java.io.File
import kotlin.math.min
import kotlin.math.roundToInt
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Bitmaps decodificados de um [RetratoPacote] (camadas pelo `id`, olhos/bocas pelo código). */
class BitmapsRetrato(
    val camadas: Map<String, ImageBitmap>,
    val olhos: Map<String, ImageBitmap>,
    val bocas: Map<String, ImageBitmap>,
) {
    companion object {
        /** Decodifica com `ImageDecoder` (o pacote já vem no lado da tela, sem reescala). Bloqueante. */
        fun carregar(p: RetratoPacote): BitmapsRetrato {
            fun dec(arq: String): ImageBitmap =
                ImageDecoder.decodeBitmap(ImageDecoder.createSource(File(p.dir, arq))).asImageBitmap()
            val m = p.manifesto
            return BitmapsRetrato(
                camadas = m.camadas.mapNotNull { c -> c.arq?.let { c.id to dec(it) } }.toMap(),
                olhos = m.olhos.mapValues { dec(it.value.arq) },
                bocas = m.bocas.mapValues { dec(it.value.arq) },
            )
        }
    }
}

/**
 * Retrato animado (spec §4.3, design §7.1). Um `withFrameNanos` num `LaunchedEffect` que só roda
 * com o `Lifecycle` ≥ `STARTED` (R1.7) passa pelo [MotorQuadros] e escreve o [Quadro] num
 * `mutableStateOf` lido só no `onDrawBehind` (invalida o desenho, não recompõe). `contain` no
 * retângulo; respiração (`dyRespiracao` em px da base 1024 × `lado/base`) no grupo `busto`. Sem
 * pacote (ou bitmaps falhando) → silhueta rosa (R1.5). Fundo (gradiente + brilho) num `ImageBitmap`
 * refeito só quando o tamanho muda. dono: A2.2.
 */
@Composable
fun Pintor(
    pacote: RetratoPacote?,
    animador: Animador,
    estado: () -> EstadoRetrato,
    nivel: () -> Float,
    modifier: Modifier = Modifier,
) {
    val quadro = remember { mutableStateOf<Quadro?>(null) }
    val motor = remember(animador) { MotorQuadros(Cadencia(animador)) { quadro.value = it } }
    val estadoAtual by rememberUpdatedState(estado)
    val nivelAtual by rememberUpdatedState(nivel)
    val dono = LocalLifecycleOwner.current
    LaunchedEffect(dono, motor) {
        dono.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                withFrameNanos { t -> motor.aoQuadro(t, estadoAtual(), nivelAtual()) }
            }
        }
    }
    val bitmaps by produceState<BitmapsRetrato?>(null, pacote) {
        value = pacote?.let { p ->
            withContext(Dispatchers.IO) {
                try {
                    BitmapsRetrato.carregar(p)
                } catch (e: Exception) {
                    null // arte quebrada → placeholder (R1.5)
                }
            }
        }
    }
    Layout(
        modifier = modifier.drawWithCache {
            val fundo = fundoEstatico(size, this)
            val bm = bitmaps
            onDrawBehind {
                drawImage(fundo)
                val q = quadro.value
                if (pacote != null && bm != null) desenharRetrato(pacote, bm, q) else desenharSilhueta(q)
            }
        },
    ) { _, c -> layout(c.maxWidth, c.maxHeight) {} }
}

/** Escala e deslocamento do `contain` de um quadrado de [lado] em [area]. */
internal fun conter(area: Size, lado: Int): Pair<Float, Offset> {
    val esc = min(area.width, area.height) / lado
    return esc to Offset((area.width - lado * esc) / 2f, (area.height - lado * esc) / 2f)
}

private fun DrawScope.desenharRetrato(p: RetratoPacote, bm: BitmapsRetrato, q: Quadro?) {
    val m = p.manifesto
    val lado = if (m.lado > 0) m.lado else p.lado
    val (esc, org) = conter(size, lado)
    val dy = (q?.dyRespiracao ?: 0f) * lado / m.base * esc
    fun img(b: ImageBitmap?, x: Int, y: Int, w: Int, h: Int, mover: Boolean) {
        b ?: return
        val top = org.y + y * esc + if (mover) dy else 0f
        drawImage(
            b,
            dstOffset = IntOffset((org.x + x * esc).roundToInt(), top.roundToInt()),
            dstSize = IntSize((w * esc).roundToInt(), (h * esc).roundToInt()),
        )
    }
    for (c in m.camadas) {
        val busto = c.grupo == "busto"
        when {
            c.arq != null -> img(bm.camadas[c.id], c.x, c.y, c.w, c.h, busto)
            c.id == "olhos" && q != null ->
                m.olhos[q.olhos]?.let { r -> img(bm.olhos[q.olhos], r.x, r.y, r.w, r.h, busto) }
            c.id == "boca" && q != null ->
                m.bocas[q.boca]?.let { r -> img(bm.bocas[q.boca], r.x, r.y, r.w, r.h, busto) }
        }
    }
}

/** Placeholder R1.5: busto rosa na base 1024 (cabeça + ombros), respirando como o retrato. */
private fun DrawScope.desenharSilhueta(q: Quadro?) {
    val (esc, org) = conter(size, BASE)
    val dy = (q?.dyRespiracao ?: 0f) * esc
    translate(org.x, org.y + dy) {
        val cor = ROSA.copy(alpha = if (q?.acordada == false) 0.35f else 0.55f)
        drawCircle(cor, radius = 150f * esc, center = Offset(512f * esc, 400f * esc))
        val ombros = Path().apply {
            moveTo(222f * esc, 1024f * esc)
            cubicTo(222f * esc, 700f * esc, 360f * esc, 600f * esc, 512f * esc, 600f * esc)
            cubicTo(664f * esc, 600f * esc, 802f * esc, 700f * esc, 802f * esc, 1024f * esc)
            close()
        }
        drawPath(ombros, cor)
    }
}

/** `fundo0`→`fundo1` + brilho `rosa` (alfa 0,35, raio 60 % da largura; spec §3.1), pintado uma vez num `ImageBitmap` do tamanho da área. */
private fun fundoEstatico(area: Size, ds: androidx.compose.ui.unit.Density): ImageBitmap {
    val w = area.width.roundToInt().coerceAtLeast(1)
    val h = area.height.roundToInt().coerceAtLeast(1)
    val img = ImageBitmap(w, h)
    CanvasDrawScope().draw(ds, androidx.compose.ui.unit.LayoutDirection.Ltr, Canvas(img), Size(w.toFloat(), h.toFloat())) {
        drawRect(Brush.verticalGradient(listOf(Color(0xFF07060B), Color(0xFF120C18))))
        drawCircle(
            Brush.radialGradient(
                listOf(ROSA.copy(alpha = 0.35f), Color.Transparent),
                center = Offset(w / 2f, h * 0.45f), radius = w * 0.6f,
            ),
            radius = w * 0.6f, center = Offset(w / 2f, h * 0.45f),
        )
    }
    return img
}

private const val BASE = 1024
private val ROSA = Color(0xFFF2A7C3) // `rosa` do tema (spec §3.1)
