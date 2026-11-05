package br.com.dekasis.condessa.ui.confirma

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import br.com.dekasis.condessa.ui.gaveta.Moldura
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Cartão de confirmação (R3.5): "Confirmar" pede 2 toques em 3 s. dono: A4.3. */
@Composable
fun TelaConfirma(c: ControleConfirma, pedido: String, voltar: () -> Unit) {
    LaunchedEffect(pedido) { c.abrir(pedido) }
    val cartao by c.cartao.collectAsStateWithLifecycle()
    val escopo = rememberCoroutineScope()
    val k = cartao?.takeIf { it.pedido == pedido }
    LaunchedEffect(k?.fase) {
        if (k?.fase == FaseConfirma.ARMADO) {
            delay(3_100)
            c.desarmar()
        }
    }
    Moldura("Confirmar", voltar) {
        if (k == null) return@Moldura
        Column(Modifier.fillMaxWidth().background(Cores.fundo1, RoundedCornerShape(16.dp)).padding(20.dp)) {
            Text(k.descricao, style = Estilos.legenda, color = Cores.texto)
            k.aviso?.let {
                Spacer(Modifier.height(12.dp))
                Text(it, style = Estilos.corpo, color = if (k.fase == FaseConfirma.EXPIROU) Cores.erro else Cores.aviso)
            }
            val aberto = k.fase == FaseConfirma.AGUARDANDO || k.fase == FaseConfirma.ARMADO
            Spacer(Modifier.height(20.dp))
            if (aberto) {
                Row {
                    Button(
                        onClick = { escopo.launch { c.tocarConfirmar() } },
                        modifier = Modifier.height(48.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = if (k.fase == FaseConfirma.ARMADO) Cores.erro else Cores.rosa),
                    ) { Text(if (k.fase == FaseConfirma.ARMADO) "CONFIRMAR DE NOVO" else "CONFIRMAR", style = Estilos.rotulo, color = Cores.fundo0) }
                    TextButton(onClick = { escopo.launch { c.recusar() } }, modifier = Modifier.height(48.dp).padding(start = 12.dp)) {
                        Text("RECUSAR", style = Estilos.rotulo, color = Cores.texto2)
                    }
                }
            } else if (k.fase != FaseConfirma.ENVIANDO) {
                TextButton(onClick = voltar, modifier = Modifier.height(48.dp)) { Text("FECHAR", style = Estilos.rotulo, color = Cores.lilas) }
            }
        }
    }
}
