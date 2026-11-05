package br.com.dekasis.condessa.ui.parear

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import br.com.dekasis.condessa.Grafo
import br.com.dekasis.condessa.prefs
import br.com.dekasis.condessa.ui.ajustes.LojaDataStore
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import kotlinx.coroutines.launch

/** Tela Parear (R6, spec §3.4): endereço e código digitados; QR fica para L. Só compila. dono: A4.4. */
@Composable
fun TelaParear(controle: ControleParear) {
    val s by controle.estado.collectAsState()
    val escopo = rememberCoroutineScope()
    Column(
        Modifier.fillMaxSize().background(Cores.fundo0).verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("PAREAR COM A AYANAMI", style = Estilos.rotulo, color = Cores.lilas)
        Text("O código de 6 dígitos aparece no HUD do PC.", style = Estilos.corpo, color = Cores.texto2)
        OutlinedTextField(
            value = s.endereco,
            onValueChange = controle::endereco,
            label = { Text("Endereço") },
            placeholder = { Text(RegrasParear.EXEMPLO_ENDERECO) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = s.codigo,
            onValueChange = controle::codigo,
            label = { Text("Código") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = s.nome,
            onValueChange = controle::nome,
            label = { Text("Nome do aparelho") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        s.erro?.let { Text(it, style = Estilos.corpo, color = Cores.erro) }
        Button(
            onClick = { escopo.launch { controle.parear() } },
            enabled = !s.enviando,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
        ) {
            Text(if (s.enviando) "Pareando…" else "Parear")
        }
    }
}

/** Parear ligado ao `Grafo`: [aoParear] liga SSE/`/saude` e vai à tela A. Só compila. dono: A4.4. */
@Composable
fun TelaParearConectada(grafo: Grafo, aoParear: () -> Unit) {
    val contexto = LocalContext.current
    val controle = remember {
        ControleParear(
            trocar = grafo.api::trocarCodigo,
            cofre = grafo.cofre,
            gravarNome = LojaDataStore(contexto.prefs)::gravarNome,
            aoParear = aoParear,
        )
    }
    TelaParear(controle)
}
