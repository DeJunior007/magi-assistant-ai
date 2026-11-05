package br.com.dekasis.condessa.ui.telaa

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameMillis
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import br.com.dekasis.condessa.estado.EstadoCondessa
import br.com.dekasis.condessa.estado.UiEstado
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first

/** Só o que a tela lê: [TelaA] não conhece o `Grafo`, para rodar com `UiEstado` injetado. */
data class DadosTelaA(
    val ui: UiEstado,
    val pcOnline: Boolean? = null,
    val naFila: List<String> = emptyList(),
    val tvs: List<String>? = null,
    val noticias: Int = 0,
    val escutaLigada: Boolean = false,
    val dica: String? = null,
)

/** O que a tela pede. */
class AcoesTelaA(
    val segurar: () -> Unit,
    val soltar: () -> Unit,
    val cancelar: () -> Unit,
    val enviarTexto: (String) -> ControleTelaA.ResultadoTexto,
    val acaoFaixa: (AcaoFaixa) -> Unit,
    val pilula: (DestinoPilula) -> Unit,
    val gaveta: () -> Unit,
    val limparDica: () -> Unit,
    val dica: (String) -> Unit,
)

/**
 * Tela A (spec §3.2): retrato, topo, faixa, legenda, onda, pílulas, base e teclado; em paisagem o retrato
 * fica à esquerda. [retrato] recebe o `Modifier` da área: é o `Pintor`. dono: A4.2.
 */
@Composable
fun TelaA(
    dados: DadosTelaA,
    nivel: StateFlow<Float>,
    relogio: () -> Long,
    acoes: AcoesTelaA,
    retrato: @Composable (Modifier) -> Unit,
) {
    var teclado by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(dados.dica) {
        if (dados.dica != null) {
            delay(DICA_MS)
            acoes.limparDica()
        }
    }
    val inferior: @Composable ColumnScope.(Modifier) -> Unit = { mLegenda ->
        BlocoLegenda(dados, mLegenda)
        Onda(nivel, relogio)
        if (teclado) CampoTexto(acoes, aoFechar = { teclado = false })
        Pilulas(dados, acoes)
        Base(dados, relogio, acoes, aoTeclado = { teclado = !teclado })
    }
    // Atrás das barras do sistema: fundo0 em cima, fundo1 embaixo, como o que encosta nelas.
    Box(Modifier.fillMaxSize().background(Brush.verticalGradient(0.5f to Cores.fundo0, 0.5f to Cores.fundo1))) {
    BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding().background(Cores.fundo0)) {
        if (maxWidth > maxHeight) {
            val metade = maxWidth / 2
            Row(Modifier.fillMaxSize()) {
                retrato(Modifier.width(metade).fillMaxHeight())
                Column(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Cores.fundo0, Cores.fundo1)))) {
                    Topo(dados)
                    Faixa(dados, acoes)
                    inferior(Modifier.weight(1f).fillMaxWidth())
                }
            }
        } else {
            val alturaTotal = maxHeight
            Column(Modifier.fillMaxSize()) {
                Topo(dados)
                Faixa(dados, acoes)
                // Fundo sem emenda: fundo0 acima do Pintor, o gradiente dele, fundo1 abaixo (base alinhada à legenda).
                BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
                    val lado = minOf(maxWidth, maxHeight)
                    retrato(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(lado))
                }
                Column(Modifier.fillMaxWidth().background(Cores.fundo1)) {
                    inferior(Modifier.fillMaxWidth().heightIn(max = alturaTotal * 0.3f))
                }
            }
        }
    }
    }
}

@Composable
private fun Topo(d: DadosTelaA) {
    val modo = rotuloModo(modoExibido(d.ui, d.pcOnline))
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(horizontal = MARGEM),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text("● " + rotuloEstado(d.ui.condessa), style = Estilos.estado, color = Cores.rosa)
        Text(
            modo.texto,
            style = Estilos.estado,
            color = when (modo.tom) {
                TomModo.OK -> Cores.ok
                TomModo.LILAS -> Cores.lilas
                TomModo.SECUNDARIO -> Cores.texto2
            },
        )
    }
}

@Composable
private fun Faixa(d: DadosTelaA, acoes: AcoesTelaA) {
    val f = faixaVista(d.ui.faixa) ?: return
    Row(
        Modifier.fillMaxWidth().heightIn(min = 40.dp).background(Cores.fundo1).padding(horizontal = MARGEM),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(f.texto, Modifier.weight(1f), style = Estilos.falaPedro, color = Cores.aviso)
        f.acao?.let { a ->
            TextButton(onClick = { acoes.acaoFaixa(a) }, Modifier.heightIn(min = BotaoTelaA.ACAO_FAIXA.ladoDp.dp)) {
                Text(rotuloAcao(a), style = Estilos.rotulo, color = Cores.lilas)
            }
        }
    }
}

@Composable
private fun BlocoLegenda(d: DadosTelaA, modifier: Modifier) {
    val rolagem = rememberScrollState()
    LaunchedEffect(d.ui.legenda) { rolagem.scrollTo(rolagem.maxValue) }
    Column(modifier.padding(horizontal = MARGEM)) {
        falaVista(d.ui, d.naFila)?.let { f ->
            Text(
                if (f.naFila) "\"${f.texto}\" (na fila)" else "\"${f.texto}\"",
                style = Estilos.falaPedro,
                color = Cores.texto2,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.fillMaxWidth(),
            )
        }
        // Até 4 linhas no fluxo; o máximo de 30 % da altura e a fonte grande do sistema caem na rolagem.
        Text(
            d.ui.legenda,
            style = Estilos.legenda,
            color = Cores.texto,
            modifier = Modifier.fillMaxWidth().verticalScroll(rolagem),
        )
    }
}

/** 24 barras de 3 dp; lê o nível no desenho e só anima com som (R3.2). */
@Composable
private fun Onda(nivel: StateFlow<Float>, relogio: () -> Long) {
    val onda = remember { OndaVoz() }
    var quadro by remember { mutableIntStateOf(0) }
    LaunchedEffect(nivel) {
        while (true) {
            nivel.first { it > 0f }
            onda.acordar()
            do {
                withFrameMillis { onda.avancar(nivel.value, relogio()) }
                quadro++
            } while (!onda.parada)
        }
    }
    Canvas(Modifier.fillMaxWidth().height(32.dp).padding(horizontal = MARGEM)) {
        quadro // invalida só o desenho
        val barra = 3.dp.toPx()
        val meio = size.height / 2f
        if (onda.parada) {
            drawLine(Cores.rosa.copy(alpha = 0.5f), Offset(0f, meio), Offset(size.width, meio), 1.dp.toPx())
            return@Canvas
        }
        val passo = (size.width - barra) / (OndaVoz.BARRAS - 1)
        onda.alturas.forEachIndexed { i, a ->
            val h = (a * size.height).coerceAtLeast(1.dp.toPx())
            drawRoundRect(
                Cores.rosa,
                topLeft = Offset(i * passo, meio - h / 2f),
                size = Size(barra, h),
                cornerRadius = CornerRadius(barra / 2f),
            )
        }
    }
}

@Composable
private fun CampoTexto(acoes: AcoesTelaA, aoFechar: () -> Unit) {
    var texto by rememberSaveable { mutableStateOf("") }
    val enviar = {
        val limpo = texto.trim()
        if (limpo.isNotEmpty() && acoes.enviarTexto(limpo) != ControleTelaA.ResultadoTexto.FILA_CHEIA) {
            texto = ""
            aoFechar()
        }
    }
    OutlinedTextField(
        value = texto,
        onValueChange = { texto = it },
        modifier = Modifier.fillMaxWidth().padding(horizontal = MARGEM, vertical = 4.dp),
        textStyle = Estilos.corpo,
        placeholder = { Text("Escreva para a Condessa", style = Estilos.corpo) },
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
        keyboardActions = KeyboardActions(onSend = { enviar() }),
        maxLines = 3,
    )
}

@Composable
private fun Pilulas(d: DadosTelaA, acoes: AcoesTelaA) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = MARGEM),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        pilulas(d.tvs, d.noticias).forEach { p ->
            // Área de toque de 48 dp (o Material garante); o desenho de 36 dp é a spec §3.2.
            OutlinedButton(
                onClick = { acoes.pilula(p.destino) },
                Modifier.heightIn(min = BotaoTelaA.PILULA.ladoDp.dp),
                border = BorderStroke(1.dp, Cores.lilas),
            ) {
                Text(p.rotulo.uppercase(), style = Estilos.rotulo, color = Cores.lilas)
            }
        }
    }
}

@Composable
private fun Base(d: DadosTelaA, relogio: () -> Long, acoes: AcoesTelaA, aoTeclado: () -> Unit) {
    Column(Modifier.fillMaxWidth().heightIn(min = 112.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = MARGEM),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            IconeTeclado(aoTeclado)
            BotaoFalar(d, relogio, acoes)
            IconeGaveta(acoes.gaveta)
        }
        Text(
            d.dica ?: dicaBase(d.escutaLigada),
            style = Estilos.dica,
            color = Cores.texto2,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(horizontal = MARGEM),
        )
        Spacer(Modifier.height(4.dp))
    }
}

@Composable
private fun BotaoFalar(d: DadosTelaA, relogio: () -> Long, acoes: AcoesTelaA) {
    val acoesAtuais by rememberUpdatedState(acoes)
    val limitePx = with(LocalDensity.current) { LIMITE_ARRASTO.toPx() }
    val desc = BotaoTelaA.FALAR.descricao.orEmpty()
    Surface(
        shape = CircleShape,
        color = Cores.rosa,
        modifier = Modifier
            .size(BotaoTelaA.FALAR.ladoDp.dp)
            .alpha(if (vozHabilitada(d.ui)) 1f else 0.4f)
            .semantics {
                contentDescription = desc
                role = Role.Button
            }
            .pointerInput(limitePx) {
                val gesto = GestoFalar(relogio, limitePx)
                fun fazer(a: GestoFalar.Acao) = when (a) {
                    GestoFalar.Acao.ACORDAR -> acoesAtuais.segurar()
                    GestoFalar.Acao.SOLTAR -> acoesAtuais.soltar()
                    GestoFalar.Acao.SOLTAR_COM_DICA -> {
                        acoesAtuais.soltar()
                        acoesAtuais.dica(FRASE_DICA_TOQUE)
                    }
                    GestoFalar.Acao.CANCELAR -> acoesAtuais.cancelar()
                    GestoFalar.Acao.NADA -> Unit
                }
                awaitEachGesture {
                    awaitFirstDown()
                    fazer(gesto.descer())
                    try {
                        while (true) {
                            val ev = awaitPointerEvent()
                            val p = ev.changes.firstOrNull() ?: break
                            if (!p.pressed) {
                                fazer(gesto.subir())
                                break
                            }
                            p.consume()
                            fazer(
                                gesto.mover(
                                    foraDoBotao(p.position.x, p.position.y, size.width.toFloat(), size.height.toFloat()),
                                ),
                            )
                        }
                    } finally {
                        fazer(gesto.interromper())
                    }
                }
            },
    ) {
        Box(contentAlignment = Alignment.Center) {
            Text(
                if (d.ui.condessa == EstadoCondessa.OUVINDO) "◉" else "FALAR",
                style = Estilos.rotulo,
                color = Cores.fundo0,
            )
        }
    }
}

@Composable
private fun IconeTeclado(aoClicar: () -> Unit) {
    IconButton(
        onClick = aoClicar,
        modifier = Modifier.size(BotaoTelaA.TECLADO.ladoDp.dp).semantics { contentDescription = BotaoTelaA.TECLADO.descricao.orEmpty() },
    ) {
        Canvas(Modifier.size(24.dp)) {
            val s = size.width
            drawRoundRect(
                Cores.lilas,
                topLeft = Offset(0f, s * 0.2f),
                size = Size(s, s * 0.6f),
                cornerRadius = CornerRadius(s * 0.08f),
                style = Stroke(1.5.dp.toPx()),
            )
            for (i in 0..3) drawCircle(Cores.lilas, s * 0.04f, Offset(s * (0.2f + i * 0.2f), s * 0.4f))
            drawLine(Cores.lilas, Offset(s * 0.3f, s * 0.62f), Offset(s * 0.7f, s * 0.62f), 1.5.dp.toPx())
        }
    }
}

@Composable
private fun IconeGaveta(aoClicar: () -> Unit) {
    IconButton(
        onClick = aoClicar,
        modifier = Modifier.size(BotaoTelaA.GAVETA.ladoDp.dp).semantics { contentDescription = BotaoTelaA.GAVETA.descricao.orEmpty() },
    ) {
        Canvas(Modifier.size(24.dp)) {
            for (i in 0..2) drawCircle(Cores.lilas, size.width * 0.08f, Offset(size.width * (0.2f + i * 0.3f), size.height / 2f))
        }
    }
}

private val MARGEM = 16.dp
private val LIMITE_ARRASTO = 48.dp
private const val DICA_MS = 3_000L
