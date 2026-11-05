package br.com.dekasis.condessa.ui.ajustes

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import br.com.dekasis.condessa.Grafo
import br.com.dekasis.condessa.prefs
import br.com.dekasis.condessa.retrato.android.RetratoCache
import br.com.dekasis.condessa.ui.tema.Cores
import br.com.dekasis.condessa.ui.tema.Estilos
import br.com.dekasis.condessa.update.PermissaoInstalar
import br.com.dekasis.condessa.update.TrabalhoVersao
import br.com.dekasis.condessa.update.UpdateApp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch

/** As chaves da §8.2 no DataStore `prefs`. Só compila (DataStore real não roda no JVM puro). dono: A4.4. */
class LojaDataStore(private val ds: DataStore<Preferences>) : LojaPrefs {
    override suspend fun ler(): PrefsAjustes {
        val p = ds.data.first()
        val d = PrefsAjustes()
        return PrefsAjustes(
            nome = p[s(Chave.NOME)] ?: d.nome,
            push = p[b(Chave.PUSH)] ?: d.push,
            pushComPc = p[b(Chave.PUSH_COM_PC)] ?: d.pushComPc,
            silencio = p[s(Chave.SILENCIO)] ?: d.silencio,
            tvPadrao = p[s(Chave.TV_PADRAO)] ?: d.tvPadrao,
            vozEmTexto = p[b(Chave.VOZ_EM_TEXTO)] ?: d.vozEmTexto,
            escutaAppAberto = p[b(Chave.ESCUTA_APP_ABERTO)] ?: d.escutaAppAberto,
            escutaSegundoPlano = p[b(Chave.ESCUTA_SEGUNDO_PLANO)] ?: d.escutaSegundoPlano,
            saidaAudio = p[s(Chave.SAIDA_AUDIO)] ?: d.saidaAudio,
        )
    }

    override suspend fun gravar(p: PrefsAjustes) {
        ds.edit {
            it[s(Chave.NOME)] = p.nome
            it[b(Chave.PUSH)] = p.push
            it[b(Chave.PUSH_COM_PC)] = p.pushComPc
            it[s(Chave.SILENCIO)] = p.silencio
            if (p.tvPadrao == null) it.remove(s(Chave.TV_PADRAO)) else it[s(Chave.TV_PADRAO)] = p.tvPadrao
            it[b(Chave.VOZ_EM_TEXTO)] = p.vozEmTexto
            it[b(Chave.ESCUTA_APP_ABERTO)] = p.escutaAppAberto
            it[b(Chave.ESCUTA_SEGUNDO_PLANO)] = p.escutaSegundoPlano
            it[s(Chave.SAIDA_AUDIO)] = p.saidaAudio
        }
    }

    /** Só o nome (gravado no pareamento). */
    suspend fun gravarNome(nome: String) {
        ds.edit { it[s(Chave.NOME)] = nome }
    }

    private fun s(c: Chave) = stringPreferencesKey(c.nome)
    private fun b(c: Chave) = booleanPreferencesKey(c.nome)
}

fun versaoDoApp(context: Context): String =
    runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull() ?: "?"

/** Ajustes ligados ao [grafo] (R5.5). Só compila: sem Compose UI test. dono: A4.4. */
@Composable
fun TelaAjustesConectada(grafo: Grafo, aoSair: () -> Unit, abrirDiagnostico: () -> Unit) {
    val contexto = LocalContext.current
    val controle = remember {
        ControleAjustes(
            loja = LojaDataStore(contexto.prefs),
            sincronizar = grafo.api::preferencias,
            sairDaAyanami = grafo.api::sair,
            aoSair = aoSair,
        )
    }
    val toques = remember { ContadorToques(grafo.relogio) }
    val escopo = rememberCoroutineScope()
    val s by controle.estado.collectAsState()
    val tvs by grafo.tvs.collectAsState()
    val update by UpdateApp.estado.collectAsState()
    val movel by grafo.perguntaMovel.collectAsState()
    var fraseArte by remember { mutableStateOf<String?>(null) }
    var confirmarSair by remember { mutableStateOf(false) }
    val versao = remember { versaoDoApp(contexto) }
    LaunchedEffect(Unit) { controle.carregar() }

    fun baixarArte() = escopo.launch {
        fraseArte = "Baixando…"
        fraseArte = try {
            ControleAjustes.fraseArte(grafo.baixarArte())
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            "Não consegui baixar a arte; tenta de novo."
        }
    }

    val p = s.prefs
    Column(
        Modifier.fillMaxSize().background(Cores.fundo0).verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Text("AJUSTES", style = Estilos.rotulo, color = Cores.lilas)
        s.aviso?.let { Text(it, style = Estilos.corpo, color = Cores.aviso, modifier = Modifier.clickable { controle.dispensarAviso() }) }
        Linha("Nome do aparelho", p.nome + " (muda ao parear de novo)")

        Secao("NOTIFICAÇÕES")
        Chavinha("Notificações", p.push) { v -> escopo.launch { controle.push(v) } }
        Chavinha("Avisar com o PC ligado", p.pushComPc) { v -> escopo.launch { controle.pushComPc(v) } }
        var silencio by remember(p.silencio) { mutableStateOf(p.silencio) }
        OutlinedTextField(
            value = silencio,
            onValueChange = { silencio = it },
            label = { Text("Silêncio (23:00-07:30; vazio = sem)") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        TextButton(onClick = { escopo.launch { controle.silencio(silencio) } }) { Text("Gravar silêncio") }

        Secao("TV PADRÃO")
        (listOf<String?>(null) + tvs.orEmpty()).forEach { tv ->
            Opcao(tv ?: "Nenhuma", p.tvPadrao == tv) { escopo.launch { controle.tvPadrao(tv) } }
        }

        Secao("VOZ")
        Chavinha("Voz nas respostas de texto", p.vozEmTexto) { v -> escopo.launch { controle.vozEmTexto(v) } }
        Chavinha("Escuta por \"Condessa\" (app aberto)", p.escutaAppAberto) { v -> escopo.launch { controle.escutaAppAberto(v) } }
        Chavinha("Escuta em segundo plano (em breve)", p.escutaSegundoPlano, habilitado = false) { }
        Opcao("Saída: automática", p.saidaAudio == PrefsAjustes.SAIDA_AUTO) { escopo.launch { controle.saidaAudio(PrefsAjustes.SAIDA_AUTO) } }
        Opcao("Saída: sempre alto-falante", p.saidaAudio == PrefsAjustes.SAIDA_ALTO_FALANTE) {
            escopo.launch { controle.saidaAudio(PrefsAjustes.SAIDA_ALTO_FALANTE) }
        }

        Secao("ARTE")
        movel?.let { bytes ->
            Text(RetratoCache.fraseMovel(bytes), style = Estilos.corpo, color = Cores.aviso)
        }
        OutlinedButton(onClick = { baixarArte() }, modifier = Modifier.heightIn(min = 48.dp)) { Text("Baixar a arte de novo") }
        fraseArte?.let { Text(it, style = Estilos.corpo, color = Cores.texto2) }

        Secao("VERSÃO")
        Text(
            "Versão $versao",
            style = Estilos.estado,
            color = Cores.texto2,
            modifier = Modifier.heightIn(min = 48.dp).clickable { if (toques.tocar()) abrirDiagnostico() }.padding(vertical = 12.dp),
        )
        val permissao = remember(update) { PermissaoInstalar.estado(contexto) }
        ControleAjustes.textoUpdate(update, permissao)?.let { t ->
            Text(t, style = Estilos.corpo, color = Cores.aviso)
            if (t == PermissaoInstalar.FAIXA_AJUSTES) {
                Text(PermissaoInstalar.EXPLICACAO, style = Estilos.corpo, color = Cores.texto2)
                TextButton(onClick = {
                    PermissaoInstalar.marcarPedido(contexto)
                    contexto.startActivity(PermissaoInstalar.intentAjustes(contexto))
                }) { Text("Permitir instalar") }
            }
        }
        OutlinedButton(onClick = { TrabalhoVersao.agora(contexto) }, modifier = Modifier.heightIn(min = 48.dp)) {
            Text("Procurar atualização")
        }

        Secao("CONTA")
        if (confirmarSair) {
            Text("Sair apaga o token deste aparelho; para voltar, pareie de novo.", style = Estilos.corpo, color = Cores.texto2)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { escopo.launch { controle.sair() } }, enabled = !s.saindo) { Text("Sair mesmo") }
                TextButton(onClick = { confirmarSair = false }) { Text("Ficar") }
            }
        } else {
            OutlinedButton(onClick = { confirmarSair = true }, modifier = Modifier.heightIn(min = 48.dp)) { Text("Sair") }
        }
    }
}

@Composable
private fun Secao(titulo: String) {
    Text(titulo, style = Estilos.dica, color = Cores.lilas, modifier = Modifier.padding(top = 16.dp))
}

@Composable
private fun Linha(rotulo: String, valor: String) {
    Column(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
        Text(rotulo, style = Estilos.corpo, color = Cores.texto)
        Text(valor, style = Estilos.falaPedro, color = Cores.texto2)
    }
}

@Composable
private fun Chavinha(rotulo: String, valor: Boolean, habilitado: Boolean = true, aoMudar: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(rotulo, style = Estilos.corpo, color = if (habilitado) Cores.texto else Cores.texto2, modifier = Modifier.weight(1f))
        Switch(checked = valor, onCheckedChange = aoMudar, enabled = habilitado)
    }
}

@Composable
private fun Opcao(rotulo: String, marcado: Boolean, aoEscolher: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(onClick = aoEscolher),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text((if (marcado) "● " else "○ ") + rotulo, style = Estilos.corpo, color = if (marcado) Cores.rosa else Cores.texto)
    }
}
