package br.com.dekasis.condessa.ui.servidor

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import br.com.dekasis.condessa.ui.gaveta.Moldura
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import kotlinx.coroutines.launch

/** Servidor (R5.4): linhas do vigia + resumo do `/saude`. dono: A4.3. */
@Composable
fun TelaServidor(c: ControleServidor, voltar: () -> Unit) {
    LaunchedEffect(Unit) { c.carregar() }
    val e by c.estado.collectAsStateWithLifecycle()
    val escopo = rememberCoroutineScope()
    Moldura("Servidor", voltar) {
        Column(Modifier.verticalScroll(rememberScrollState())) {
            e.resumo?.let { Text(it, style = Estilos.corpo, color = Cores.texto, modifier = Modifier.padding(bottom = 12.dp)) }
            e.aviso?.let { Text(it, style = Estilos.corpo, color = Cores.aviso, modifier = Modifier.padding(bottom = 8.dp)) }
            e.linhas.forEach { l ->
                Row(Modifier.fillMaxWidth().heightIn(min = 40.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(l.rotulo.uppercase(), style = Estilos.rotulo, color = Cores.lilas, modifier = Modifier.width(110.dp))
                    Text(l.valor, style = Estilos.estado, color = corDe(l.nivel))
                }
            }
            TextButton(onClick = { escopo.launch { c.carregar() } }, enabled = !e.carregando, modifier = Modifier.heightIn(min = 48.dp)) {
                Text(if (e.carregando) "LENDO…" else "ATUALIZAR", style = Estilos.rotulo, color = Cores.lilas)
            }
        }
    }
}

private fun corDe(n: Nivel) = when (n) {
    Nivel.OK -> Cores.ok
    Nivel.AVISO -> Cores.aviso
    Nivel.ERRO -> Cores.erro
    Nivel.NEUTRO -> Cores.texto
}
