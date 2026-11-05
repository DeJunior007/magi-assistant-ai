package br.com.dekasis.condessa.ui.telaa

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import br.com.dekasis.condessa.AcaoInicial
import br.com.dekasis.condessa.Grafo
import br.com.dekasis.condessa.retrato.android.Pintor
import br.com.dekasis.condessa.retrato.logica.Animador
import br.com.dekasis.condessa.retrato.logica.PortraitToml
import br.com.dekasis.condessa.update.TrabalhoVersao
import br.com.dekasis.condessa.voz.logica.Gatilho
import java.io.File
import java.util.Random
import kotlinx.coroutines.flow.StateFlow

/** [TelaA] ligada ao [Grafo]: permissão do microfone, `acaoInicial`, `Pintor` e ações que pedem `Context`. dono: A4.2. */
@Composable
fun TelaAConectada(
    grafo: Grafo,
    acaoInicial: StateFlow<AcaoInicial>,
    consumirAcaoInicial: () -> Unit,
    irPara: (DestinoPilula) -> Unit,
    abrirGaveta: () -> Unit,
) {
    val contexto = LocalContext.current
    val controle = grafo.controle
    val ui by grafo.maquina.estado.collectAsStateWithLifecycle()
    val pcOnline by grafo.pcOnline.collectAsStateWithLifecycle()
    val naFila by controle.naFila.collectAsStateWithLifecycle()
    val dica by controle.dica.collectAsStateWithLifecycle()
    val tvs by grafo.tvs.collectAsStateWithLifecycle()
    val pacote by grafo.pacote.collectAsStateWithLifecycle()
    val querEscuta by grafo.escutaAppAberto.collectAsStateWithLifecycle()
    val modelos by grafo.modelos.collectAsStateWithLifecycle()
    val acao by acaoInicial.collectAsStateWithLifecycle()
    val uiAtual by rememberUpdatedState(ui)

    val pedirMic = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        controle.reverEscuta()
    }
    var pediuMic by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        if (!pediuMic && !temMicrofone(contexto)) {
            pediuMic = true
            pedirMic.launch(Manifest.permission.RECORD_AUDIO)
        }
    }
    LaunchedEffect(querEscuta) { controle.reverEscuta() }
    LaunchedEffect(acao) {
        if (acao == AcaoInicial.OUVIR) {
            consumirAcaoInicial()
            controle.acordar(Gatilho.VOICE_COMMAND)
        }
    }
    val alturaPx = LocalWindowInfo.current.containerSize.height
    LaunchedEffect(alturaPx) { grafo.alturaTela(alturaPx) }

    val animador = remember(pacote) {
        val toml = pacote?.let { File(it.dir, "portrait.toml") }?.takeIf { it.isFile }?.readText().orEmpty()
        Animador(PortraitToml(toml), Random())
    }
    val dormiuEm by controle.dormiuEmMs.collectAsStateWithLifecycle()
    val dormiuAtual by rememberUpdatedState(dormiuEm)

    TelaA(
        dados = DadosTelaA(
            ui = ui,
            pcOnline = pcOnline,
            naFila = naFila,
            tvs = tvs,
            escutaLigada = querEscuta && modelos != null && temMicrofone(contexto),
            dica = dica,
        ),
        nivel = grafo.voz.nivelSaida,
        relogio = grafo.relogio,
        acoes = AcoesTelaA(
            segurar = {
                if (temMicrofone(contexto)) controle.acordar(Gatilho.SEGURAR) else pedirMic.launch(Manifest.permission.RECORD_AUDIO)
            },
            soltar = controle::soltar,
            cancelar = controle::cancelar,
            enviarTexto = controle::enviarTexto,
            acaoFaixa = { a ->
                when (a) {
                    AcaoFaixa.ABRIR_TAILSCALE -> if (!abrirTailscale(contexto)) controle.dizer(FRASE_INSTALE_TAILSCALE)
                    AcaoFaixa.TENTAR_DE_NOVO -> controle.tentarDeNovo()
                    AcaoFaixa.ATUALIZAR -> TrabalhoVersao.agora(contexto)
                }
            },
            pilula = irPara,
            gaveta = abrirGaveta,
            limparDica = { controle.dizer(null) },
            // Com a voz fora, a dica já é o motivo; o toque curto não a troca.
            dica = { if (vozHabilitada(uiAtual)) controle.dizer(it) },
        ),
    ) { modifier ->
        Pintor(
            pacote = pacote,
            animador = animador,
            estado = { estadoRetrato(uiAtual.condessa, dormiuAtual, grafo.relogio()) },
            nivel = { grafo.voz.nivelSaida.value },
            modifier = modifier,
        )
    }
}

internal fun temMicrofone(contexto: Context): Boolean =
    ContextCompat.checkSelfPermission(contexto, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

/**
 * Spec §3.3. O `Intent` implícito com pacote dispensa `<queries>` no manifesto (visibilidade de pacotes
 * filtra consultas, não `startActivity`). `false` = o Tailscale não está instalado.
 */
private fun abrirTailscale(contexto: Context): Boolean = try {
    contexto.startActivity(
        Intent(Intent.ACTION_MAIN)
            .addCategory(Intent.CATEGORY_LAUNCHER)
            .setPackage(PACOTE_TAILSCALE)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
    )
    true
} catch (_: ActivityNotFoundException) {
    false
}
