package br.com.dekasis.condessa.ui.noticias

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import br.com.dekasis.condessa.ui.gaveta.Moldura
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos

/** Notícias (R5.2): cards do feed, mais uma página perto do fim. dono: A4.3. */
@Composable
fun TelaNoticias(c: ControleNoticias, voltar: () -> Unit) {
    LaunchedEffect(Unit) { c.abrir() }
    val e by c.estado.collectAsStateWithLifecycle()
    val lista = rememberLazyListState()
    val perto by remember { derivedStateOf { (lista.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) >= lista.layoutInfo.totalItemsCount - 5 } }
    LaunchedEffect(perto, e.cards.size) { if (perto && e.cards.isNotEmpty()) c.mais() }
    Moldura("Notícias", voltar) {
        e.aviso?.let { Text(it, style = Estilos.corpo, color = Cores.aviso, modifier = Modifier.padding(bottom = 8.dp)) }
        if (e.cards.isEmpty() && !e.carregando) Text("Nada por aqui ainda.", style = Estilos.corpo, color = Cores.texto2)
        LazyColumn(state = lista) {
            items(e.cards, key = { it.ts + it.titulo }) { card ->
                Column(Modifier.fillMaxWidth().padding(vertical = 6.dp).background(Cores.fundo1, RoundedCornerShape(12.dp)).padding(14.dp)) {
                    Text(card.tipo.uppercase(), style = Estilos.dica, color = Cores.lilas)
                    Text(card.titulo, style = Estilos.corpo, color = Cores.texto)
                    if (card.resumo.isNotBlank()) Text(card.resumo, style = Estilos.falaPedro, color = Cores.texto2)
                }
            }
            if (e.carregando) item { Text("Carregando…", style = Estilos.dica, color = Cores.texto2, modifier = Modifier.padding(12.dp)) }
        }
    }
}
