package br.com.dekasis.condessa.ui.tarefas

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import br.com.dekasis.condessa.rede.logica.TarefaOut
import br.com.dekasis.condessa.ui.gaveta.Moldura
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import kotlinx.coroutines.launch

/** Tarefas (R5.3): lista por estado com progresso. dono: A4.3. */
@Composable
fun TelaTarefas(c: ControleTarefas, voltar: () -> Unit, abrir: (String) -> Unit) {
    LaunchedEffect(Unit) { c.carregar() }
    val e by c.estado.collectAsStateWithLifecycle()
    Moldura("Tarefas", voltar) {
        e.aviso?.let { Text(it, style = Estilos.corpo, color = Cores.aviso) }
        if (e.tarefas.isEmpty() && !e.carregando) Text("Nenhuma tarefa.", style = Estilos.corpo, color = Cores.texto2)
        LazyColumn {
            ControleTarefas.porEstado(e.tarefas).forEach { g ->
                item(key = "g:" + g.estado) { Text(g.rotulo.uppercase(), style = Estilos.rotulo, color = Cores.lilas, modifier = Modifier.padding(top = 12.dp)) }
                items(g.tarefas, key = { it.id }) { t -> LinhaTarefa(t) { abrir(t.id) } }
            }
        }
    }
}

@Composable
private fun LinhaTarefa(t: TarefaOut, abrir: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(vertical = 4.dp)
            .background(Cores.fundo1, RoundedCornerShape(12.dp)).clickable(onClick = abrir).padding(12.dp),
    ) {
        Text(t.titulo, style = Estilos.corpo, color = Cores.texto)
        t.frase?.let { Text(it, style = Estilos.falaPedro, color = Cores.texto2) }
        Progresso(t)
    }
}

@Composable
private fun Progresso(t: TarefaOut) {
    val f = ControleTarefas.fracao(t)
    val m = Modifier.fillMaxWidth().padding(top = 6.dp)
    when {
        f != null && ControleTarefas.podeCancelar(t) -> LinearProgressIndicator(progress = { f }, modifier = m, color = Cores.rosa)
        t.estado == "rodando" -> LinearProgressIndicator(modifier = m, color = Cores.rosa)
    }
}

/** Detalhe `tarefas/{id}`: resultado/erro e "Cancelar" (`DELETE`). */
@Composable
fun TelaTarefa(c: ControleTarefas, id: String, voltar: () -> Unit) {
    val e by c.estado.collectAsStateWithLifecycle()
    LaunchedEffect(id) { if (c.detalhe(id) == null) c.carregar() }
    val escopo = rememberCoroutineScope()
    val t = e.tarefas.firstOrNull { it.id == id }
    Moldura("Tarefa", voltar) {
        Column(Modifier.verticalScroll(rememberScrollState())) {
            e.aviso?.let { Text(it, style = Estilos.corpo, color = Cores.aviso) }
            if (t == null) {
                if (!e.carregando) Text("Não encontrei essa tarefa.", style = Estilos.corpo, color = Cores.texto2)
                return@Column
            }
            Text(t.titulo, style = Estilos.legenda, color = Cores.texto)
            Text("${t.tipo} · ${t.estado} · criada ${t.criada.take(16).replace('T', ' ')}", style = Estilos.dica, color = Cores.texto2)
            t.frase?.let { Text(it, style = Estilos.corpo, color = Cores.texto2) }
            Progresso(t)
            t.resultado?.texto?.let { Text(it, style = Estilos.corpo, color = Cores.texto, modifier = Modifier.padding(top = 12.dp)) }
            t.erro?.let { Text(it, style = Estilos.corpo, color = Cores.erro, modifier = Modifier.padding(top = 12.dp)) }
            if (ControleTarefas.podeCancelar(t)) {
                TextButton(onClick = { escopo.launch { c.cancelar(t.id) } }, modifier = Modifier.heightIn(min = 48.dp).padding(top = 12.dp)) {
                    Text("CANCELAR TAREFA", style = Estilos.rotulo, color = Cores.erro)
                }
            }
        }
    }
}
