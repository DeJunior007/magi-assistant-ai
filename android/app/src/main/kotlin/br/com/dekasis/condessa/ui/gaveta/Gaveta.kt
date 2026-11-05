package br.com.dekasis.condessa.ui.gaveta

import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.core.util.Consumer
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.compose.composable
import android.content.Intent
import br.com.dekasis.condessa.Grafo
import br.com.dekasis.condessa.push.Push
import br.com.dekasis.condessa.ui.RotaDeUrl
import br.com.dekasis.condessa.ui.Rotas
import br.com.dekasis.condessa.ui.confirma.ControleConfirma
import br.com.dekasis.condessa.ui.confirma.TelaConfirma
import br.com.dekasis.condessa.ui.noticias.ControleNoticias
import br.com.dekasis.condessa.ui.noticias.TelaNoticias
import br.com.dekasis.condessa.ui.servidor.ControleServidor
import br.com.dekasis.condessa.ui.servidor.TelaServidor
import br.com.dekasis.condessa.ui.tarefas.ControleTarefas
import br.com.dekasis.condessa.ui.tarefas.TelaTarefa
import br.com.dekasis.condessa.ui.tarefas.TelaTarefas
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import br.com.dekasis.condessa.ui.tv.ControleTv
import br.com.dekasis.condessa.ui.tv.TelaTv
import java.io.File

/** Controles das telas da gaveta; vivem com a raiz (`AppCondessa`). dono: A4.3. */
class TelasGaveta(grafo: Grafo) {
    val tv = ControleTv(grafo.api, grafo.relogio)
    val noticias = ControleNoticias(grafo.api, File(grafo.contexto.filesDir, "cache"))
    val tarefas = ControleTarefas(grafo.api)
    val servidor = ControleServidor(grafo.api)
    val confirma = ControleConfirma(grafo.api, grafo.relogio)

    /** Tela da TV aberta: o SSE `estado` recarrega a lista (R4.1). */
    @Volatile var tvAberta = false
}

/** Gaveta da spec §3.4: `ModalBottomSheet`, 5 linhas de 56 dp. dono: A4.3. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GavetaCondessa(aoFechar: () -> Unit, aoEscolher: (String) -> Unit) {
    ModalBottomSheet(onDismissRequest = aoFechar, containerColor = Cores.fundo1) {
        Column(Modifier.padding(bottom = 16.dp)) {
            Rotas.gaveta.forEach { (rotulo, rota) ->
                Box(
                    Modifier.fillMaxWidth().height(56.dp).clickable { aoEscolher(rota) }.padding(horizontal = 24.dp),
                    contentAlignment = Alignment.CenterStart,
                ) {
                    Text(rotulo.uppercase(), style = Estilos.rotulo, color = Cores.lilas)
                }
            }
        }
    }
}

/** Rotas das telas da A4.3 no `NavHost`. */
fun NavGraphBuilder.telasDaGaveta(telas: TelasGaveta, nav: NavHostController) {
    val voltar: () -> Unit = { nav.popBackStack() }
    composable(Rotas.TV) { TelaTv(telas, voltar) }
    composable(Rotas.NOTICIAS) { TelaNoticias(telas.noticias, voltar) }
    composable(Rotas.TAREFAS) { TelaTarefas(telas.tarefas, voltar) { id -> nav.navigate("tarefas/$id") } }
    composable(Rotas.TAREFA) { e -> TelaTarefa(telas.tarefas, e.arguments?.getString("id").orEmpty(), voltar) }
    composable(Rotas.SERVIDOR) { TelaServidor(telas.servidor, voltar) }
    composable(Rotas.CONFIRMA) { e -> TelaConfirma(telas.confirma, e.arguments?.getString("pedido").orEmpty(), voltar) }
}

/**
 * Leva à tela certa o que chega de fora: SSE `confirma` (R3.5) e `estado` (TV), e a URL do push
 * (`Push.EXTRA_URL` → [RotaDeUrl]) na abertura e no `onNewIntent`.
 */
@Composable
fun OuvirDestinos(grafo: Grafo, telas: TelasGaveta, nav: NavHostController) {
    LaunchedEffect(Unit) {
        grafo.orquestrador.outros.collect { ev ->
            when (ev.nome) {
                "confirma" -> telas.confirma.receber(ev.dados)?.let { nav.navigate("confirma/$it") { launchSingleTop = true } }
                "estado" -> if (telas.tvAberta) telas.tv.carregar()
            }
        }
    }
    val atividade = LocalContext.current as? ComponentActivity ?: return
    DisposableEffect(atividade) {
        fun tratar(i: Intent?) {
            val url = i?.getStringExtra(Push.EXTRA_URL) ?: return
            i.removeExtra(Push.EXTRA_URL)
            val rota = RotaDeUrl.de(url)
            if (rota != Rotas.TELA_A && grafo.pareado()) nav.navigate(rota) { launchSingleTop = true }
        }
        tratar(atividade.intent)
        val ouvinte = Consumer<Intent> { tratar(it) }
        atividade.addOnNewIntentListener(ouvinte)
        onDispose { atividade.removeOnNewIntentListener(ouvinte) }
    }
}

/** Moldura comum das telas da gaveta: título, "Voltar" e conteúdo. */
@Composable
fun Moldura(titulo: String, voltar: () -> Unit, conteudo: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxSize().background(Cores.fundo0).safeDrawingPadding().padding(horizontal = 16.dp)) {
        Row(Modifier.fillMaxWidth().height(56.dp), verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = voltar, modifier = Modifier.height(48.dp)) { Text("‹ VOLTAR", style = Estilos.rotulo, color = Cores.texto2) }
            Text(titulo.uppercase(), style = Estilos.rotulo, color = Cores.rosa, modifier = Modifier.padding(start = 8.dp).semantics { heading() })
        }
        conteudo()
    }
}
