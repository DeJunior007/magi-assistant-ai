package br.com.dekasis.condessa.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.background
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import br.com.dekasis.condessa.AcaoInicial
import br.com.dekasis.condessa.Grafo
import br.com.dekasis.condessa.rede.logica.AvisoSessao
import br.com.dekasis.condessa.ui.ajustes.TelaAjustesConectada
import br.com.dekasis.condessa.ui.ajustes.versaoDoApp
import br.com.dekasis.condessa.ui.diagnostico.TelaDiagnostico
import br.com.dekasis.condessa.ui.parear.TelaParearConectada
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import br.com.dekasis.condessa.ui.tema.TemaCondessa
import br.com.dekasis.condessa.ui.telaa.DestinoPilula
import br.com.dekasis.condessa.ui.telaa.TelaAConectada
import br.com.dekasis.condessa.update.TrabalhoVersao
import br.com.dekasis.condessa.voz.android.SessaoMidia
import kotlinx.coroutines.flow.StateFlow

/** Rotas internas da spec §3.4. dono: A4.2. */
object Rotas {
    const val TELA_A = "telaA"
    const val TV = "tv"
    const val NOTICIAS = "noticias"
    const val TAREFAS = "tarefas"
    const val TAREFA = "tarefas/{id}"
    const val SERVIDOR = "servidor"
    const val AJUSTES = "ajustes"
    const val PAREAR = "parear"
    const val CONFIRMA = "confirma/{pedido}"
    const val DIAGNOSTICO = "diagnostico"

    /** Linhas da gaveta (spec §3.4), na ordem. */
    val gaveta = listOf("TV" to TV, "Notícias" to NOTICIAS, "Tarefas" to TAREFAS, "Servidor" to SERVIDOR, "Ajustes" to AJUSTES)

    /** Telas ainda por fazer e quem faz. */
    val stubs = mapOf<String, String>(
        TV to "A4.3", NOTICIAS to "A4.3", TAREFAS to "A4.3", TAREFA to "A4.3", SERVIDOR to "A4.3", CONFIRMA to "A4.3",
    )

    fun deDestino(d: DestinoPilula): String = when (d) {
        DestinoPilula.TV -> TV
        DestinoPilula.NOTICIAS -> NOTICIAS
        DestinoPilula.TAREFAS -> TAREFAS
    }
}

/** Raiz do app (`setContent`): ciclo de vida, 401 → parear e o `NavHost`. dono: A4.2. */
@Composable
fun AppCondessa(grafo: Grafo, acaoInicial: StateFlow<AcaoInicial>, consumirAcaoInicial: () -> Unit) {
    val contexto = LocalContext.current
    val dono = LocalLifecycleOwner.current
    val nav = rememberNavController()
    DisposableEffect(dono) {
        grafo.ligar() // antes do `SessaoMidia.abrir`, que pede a porta do botão já ligada
        val observador = LifecycleEventObserver { _, e ->
            when (e) {
                Lifecycle.Event.ON_START -> {
                    SessaoMidia.abrir(contexto)
                    grafo.controle.aoVisivel()
                }
                Lifecycle.Event.ON_STOP -> {
                    SessaoMidia.fechar()
                    grafo.controle.aoFundo()
                }
                else -> Unit
            }
        }
        dono.lifecycle.addObserver(observador)
        onDispose { dono.lifecycle.removeObserver(observador) }
    }
    LaunchedEffect(Unit) {
        if (grafo.pareado()) TrabalhoVersao.agora(contexto)
        grafo.api.avisos.collect { aviso ->
            if (aviso == AvisoSessao.IrParaParear) irParaParear(nav)
        }
    }
    var gaveta by rememberSaveable { mutableStateOf(false) }
    TemaCondessa {
        NavHost(nav, startDestination = remember { if (grafo.pareado()) Rotas.TELA_A else Rotas.PAREAR }) {
            composable(Rotas.TELA_A) {
                TelaAConectada(
                    grafo = grafo,
                    acaoInicial = acaoInicial,
                    consumirAcaoInicial = consumirAcaoInicial,
                    irPara = { nav.navigate(Rotas.deDestino(it)) },
                    abrirGaveta = { gaveta = true },
                )
            }
            Rotas.stubs.forEach { (rota, dono) -> composable(rota) { TelaStub(rota, dono) } }
            // A4.4: ajustes, parear e diagnóstico
            composable(Rotas.AJUSTES) {
                TelaAjustesConectada(
                    grafo = grafo,
                    aoSair = { grafo.controle.aoFundo(); irParaParear(nav) },
                    abrirDiagnostico = { nav.navigate(Rotas.DIAGNOSTICO) },
                )
            }
            composable(Rotas.PAREAR) {
                TelaParearConectada(grafo) {
                    grafo.controle.aoVisivel()
                    TrabalhoVersao.agora(contexto)
                    nav.navigate(Rotas.TELA_A) {
                        popUpTo(nav.graph.id) { inclusive = true }
                        launchSingleTop = true
                    }
                }
            }
            composable(Rotas.DIAGNOSTICO) { TelaDiagnostico(grafo.medicoes, versaoDoApp(contexto)) }
        }
        if (gaveta) {
            Gaveta(aoFechar = { gaveta = false }) { rota ->
                gaveta = false
                nav.navigate(rota)
            }
        }
    }
}

private fun irParaParear(nav: NavHostController) {
    nav.navigate(Rotas.PAREAR) {
        popUpTo(nav.graph.id) { inclusive = true }
        launchSingleTop = true
    }
}

/** Gaveta mínima, para as rotas ficarem alcançáveis. dono: A4.3. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Gaveta(aoFechar: () -> Unit, aoEscolher: (String) -> Unit) {
    ModalBottomSheet(onDismissRequest = aoFechar, containerColor = Cores.fundo1) {
        Column {
            Rotas.gaveta.forEach { (rotulo, rota) ->
                Box(
                    Modifier.fillMaxWidth().height(56.dp).clickable { aoEscolher(rota) }.padding(horizontal = 16.dp),
                    contentAlignment = Alignment.CenterStart,
                ) {
                    Text(rotulo.uppercase(), style = Estilos.rotulo, color = Cores.lilas)
                }
            }
        }
    }
}

/** Dono: a tarefa em [dono]. */
@Composable
private fun TelaStub(rota: String, dono: String) {
    Box(Modifier.fillMaxSize().background(Cores.fundo0), contentAlignment = Alignment.Center) {
        Text("$rota — dono: $dono", style = Estilos.corpo, color = Cores.texto2)
    }
}
