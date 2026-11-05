package br.com.dekasis.condessa.ui.tv

import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.disabled
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import br.com.dekasis.condessa.ui.gaveta.Moldura
import br.com.dekasis.condessa.ui.gaveta.TelasGaveta
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Tela TV (R4). Teclas de volume físicas viram vol da TV enquanto ela está aberta (R4.5). dono: A4.3. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun TelaTv(telas: TelasGaveta, voltar: () -> Unit) {
    val c = telas.tv
    val e by c.estado.collectAsStateWithLifecycle()
    val v = ControleTv.vistaDe(e)
    val escopo = rememberCoroutineScope()
    val foco = remember { FocusRequester() }
    var comoParear by remember { mutableStateOf(false) }
    var texto by remember { mutableStateOf("") }

    DisposableEffect(Unit) {
        telas.tvAberta = true
        onDispose { telas.tvAberta = false }
    }
    LaunchedEffect(Unit) {
        c.carregar()
        runCatching { foco.requestFocus() }
    }
    LaunchedEffect(e.aviso) {
        if (e.aviso == ControleTv.TOQUE_DE_NOVO) {
            delay(3_000)
            c.limparAviso()
        }
    }

    Box(
        Modifier.focusRequester(foco).focusable().onPreviewKeyEvent { k ->
            val tecla = k.nativeKeyEvent.keyCode
            if (chaveDaTecla(tecla) == null || v.botoes.none { it.chave == chaveDaTecla(tecla) }) return@onPreviewKeyEvent false
            if (k.type == KeyEventType.KeyDown) escopo.launch { c.tecla(tecla) }
            true // consome também o KeyUp: o volume do celular não muda
        },
    ) {
        Moldura("TV", voltar) {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                if (v.semTv) {
                    Text(ControleTv.SEM_TV, style = Estilos.corpo, color = Cores.texto)
                    TextButton(onClick = { comoParear = !comoParear }, modifier = Modifier.height(48.dp)) {
                        Text("COMO PAREAR", style = Estilos.rotulo, color = Cores.lilas)
                    }
                    if (comoParear) Text(ControleTv.COMO_PAREAR, style = Estilos.corpo, color = Cores.texto2)
                    return@Column
                }
                if (v.tvs.size > 1) {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        v.tvs.forEach { t ->
                            TextButton(onClick = { c.escolher(t.id) }, modifier = Modifier.height(48.dp)) {
                                Text(t.nome, style = Estilos.rotulo, color = if (t.id == v.tv?.id) Cores.rosa else Cores.texto2)
                            }
                        }
                    }
                } else {
                    v.tv?.let { Text(it.nome, style = Estilos.rotulo, color = Cores.rosa) }
                }
                v.motivo?.let { Text(it, style = Estilos.corpo, color = Cores.aviso, modifier = Modifier.padding(vertical = 8.dp)) }
                e.aviso?.let { Text(it, style = Estilos.corpo, color = Cores.texto, modifier = Modifier.padding(vertical = 8.dp)) }
                GrupoTv.entries.forEach { g ->
                    val bs = v.botoes.filter { it.grupo == g }
                    if (bs.isEmpty()) return@forEach
                    Spacer(Modifier.height(12.dp))
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        bs.forEach { b -> BotaoControle(b, v.habilitado) { escopo.launch { if (b.repete) c.segurar(b) else c.tocar(b) } } }
                    }
                }
                if (v.digitar) {
                    Spacer(Modifier.height(12.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(texto, { texto = it }, enabled = v.habilitado, modifier = Modifier.weight(1f), label = { Text("Digitar na TV") })
                        TextButton(onClick = { escopo.launch { c.digitar(texto) }.invokeOnCompletion { texto = "" } }, enabled = v.habilitado) {
                            Text("ENVIAR", style = Estilos.rotulo, color = Cores.lilas)
                        }
                    }
                }
            }
        }
    }
}

/** Botão ≥ 48 dp; com [BotaoTv.repete] segurar repete (o job cai ao soltar). */
@Composable
private fun BotaoControle(b: BotaoTv, habilitado: Boolean, acionar: () -> kotlinx.coroutines.Job) {
    Box(
        Modifier
            .sizeIn(minWidth = 64.dp, minHeight = 48.dp)
            .background(if (b.perigosa) Cores.erro.copy(alpha = 0.18f) else Cores.fundo1, RoundedCornerShape(12.dp))
            .alpha(if (habilitado) 1f else 0.38f)
            .semantics {
                role = Role.Button
                contentDescription = b.rotulo
                if (!habilitado) disabled()
                onClick { if (habilitado) acionar(); habilitado }
            }
            .pointerInput(b, habilitado) {
                if (!habilitado) return@pointerInput
                detectTapGestures(onPress = {
                    val job = acionar()
                    tryAwaitRelease()
                    if (b.repete) job.cancel()
                })
            }
            .padding(horizontal = 12.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(b.rotulo, style = Estilos.rotulo, color = if (habilitado) Cores.texto else Cores.texto2)
    }
}
