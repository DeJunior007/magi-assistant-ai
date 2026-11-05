package br.com.dekasis.condessa.ui.diagnostico

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import br.com.dekasis.condessa.estado.AnelMedicoes
import br.com.dekasis.condessa.estado.Marco
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos

/** Uma linha da tabela: ms desde `t_soltar`; `n = 0` = ainda sem medida. */
data class LinhaDiagnostico(val marco: String, val p50: Long?, val p90: Long?, val n: Int) {
    fun texto(): String = if (n == 0) "$marco  —" else "$marco  p50 $p50 ms · p90 $p90 ms · n=$n"
}

/** O que a tela Diagnóstico mostra (design §11), puro sobre o anel de 200. dono: A4.4. */
object ModeloDiagnostico {
    fun tabela(anel: AnelMedicoes): List<LinhaDiagnostico> = Marco.entries.filter { it != Marco.SOLTAR }.map { m ->
        val p = anel.percentis(m)
        LinhaDiagnostico(m.rotulo, p?.p50, p?.p90, p?.n ?: 0)
    }

    /** As últimas [n] medições, mais nova primeiro (só turno, marco e hora). */
    fun recentes(anel: AnelMedicoes, n: Int = 40): List<String> = anel.linhas().takeLast(n).reversed()
}

/** Tela Diagnóstico (7 toques na versão). Só compila: sem Compose UI test. dono: A4.4. */
@Composable
fun TelaDiagnostico(anel: AnelMedicoes, versao: String) {
    val tabela = remember { ModeloDiagnostico.tabela(anel) }
    val recentes = remember { ModeloDiagnostico.recentes(anel) }
    Column(Modifier.fillMaxSize().background(Cores.fundo0).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("DIAGNÓSTICO", style = Estilos.rotulo, color = Cores.lilas)
        Text("Versão $versao", style = Estilos.estado, color = Cores.texto2)
        tabela.forEach { Text(it.texto(), style = Estilos.estado, color = Cores.texto) }
        Text("ÚLTIMAS MEDIÇÕES", style = Estilos.dica, color = Cores.lilas, modifier = Modifier.padding(top = 8.dp))
        LazyColumn(Modifier.fillMaxWidth()) {
            items(recentes) { l ->
                Row { Text(l, style = Estilos.estado, color = Cores.texto2) }
            }
        }
    }
}
