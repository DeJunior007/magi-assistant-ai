package br.com.dekasis.condessa

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import br.com.dekasis.condessa.estado.AnelMedicoes
import br.com.dekasis.condessa.estado.Historico
import br.com.dekasis.condessa.estado.MaquinaCondessa
import br.com.dekasis.condessa.estado.Orquestrador
import br.com.dekasis.condessa.estado.TrabalhoMeiaNoite
import br.com.dekasis.condessa.estado.acompanhar
import br.com.dekasis.condessa.push.Push
import br.com.dekasis.condessa.rede.android.ApiAyanami
import br.com.dekasis.condessa.rede.android.Cofre
import br.com.dekasis.condessa.rede.android.Conectividade
import br.com.dekasis.condessa.rede.android.SseCliente
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.Saude
import br.com.dekasis.condessa.retrato.android.ArquivoRemoto
import br.com.dekasis.condessa.retrato.android.OrigemRetrato
import br.com.dekasis.condessa.retrato.android.RetratoCache
import br.com.dekasis.condessa.retrato.android.VersaoRemota
import br.com.dekasis.condessa.retrato.logica.ResultadoRetrato
import br.com.dekasis.condessa.retrato.logica.RetratoPacote
import br.com.dekasis.condessa.ui.telaa.ControleTelaA
import br.com.dekasis.condessa.ui.telaa.FilaTexto
import br.com.dekasis.condessa.ui.telaa.PortaRota
import br.com.dekasis.condessa.ui.telaa.PortaTurnos
import br.com.dekasis.condessa.ui.telaa.temMicrofone
import br.com.dekasis.condessa.update.UpdateApp
import br.com.dekasis.condessa.voz.android.AjusteSaida
import br.com.dekasis.condessa.voz.android.Bip
import br.com.dekasis.condessa.voz.android.CodificadorOpus
import br.com.dekasis.condessa.voz.android.Gravador
import br.com.dekasis.condessa.voz.android.PipelineVozReal
import br.com.dekasis.condessa.voz.android.PortaBotao
import br.com.dekasis.condessa.voz.android.RotaAudio
import br.com.dekasis.condessa.voz.android.SessaoMidia
import br.com.dekasis.condessa.voz.android.Tocador
import br.com.dekasis.condessa.voz.android.WakeWordOnnx
import br.com.dekasis.condessa.voz.logica.Gatilho
import java.io.File
import kotlin.random.Random
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** DataStore `prefs` da spec §8.2: um só por processo. A tela de Ajustes (A4.4) grava aqui. */
internal val Context.prefs: DataStore<Preferences> by preferencesDataStore("prefs")

/** Registra o `/saude` que a `Conectividade` pede e descarta: é de onde vem o `online.pc` do topo (R3.4). */
private class SaudeVista(private val c: ClienteAyanami, private val aoVer: (Saude) -> Unit) : ClienteAyanami by c {
    override suspend fun saude(): Saude = c.saude().also(aoVer)
}

/** O `ClienteAyanami` como a porta do `RetratoCache` (`:retrato` não enxerga `:rede`). */
private class OrigemAyanami(private val c: ClienteAyanami) : OrigemRetrato {
    override suspend fun versao(): VersaoRemota? = c.retratoVersao()?.let { v ->
        VersaoRemota(
            versao = v.versao,
            pacotes = v.pacotes.entries.mapNotNull { (lado, a) -> lado.toIntOrNull()?.let { it to ArquivoRemoto(a.sha256, a.bytes) } }.toMap(),
            modelos = v.modelos?.let { ArquivoRemoto(it.sha256, it.bytes) },
            gerando = v.gerando,
        )
    }

    override suspend fun baixarPacote(lado: Int, destino: File, aPartirDe: Long): Long = c.baixarRetrato(lado, destino, aPartirDe)
    override suspend fun baixarModelos(destino: File): Long = c.baixarModelos(destino)
}

/**
 * DI manual (design §2): dependências criadas uma vez; testes montam um `Grafo` falso.
 * dono: A0.2 (esqueleto); cada tarefa acrescenta o seu campo sem mudar o construtor. Ligação da voz,
 * da rede e da sessão de mídia: A4.2.
 */
open class Grafo(val contexto: Context, val relogio: () -> Long = System::currentTimeMillis) {
    open val maquina: MaquinaCondessa by lazy { MaquinaCondessa(relogio) }

    /** Thread principal, como o `Orquestrador` e a `RotaAudio` pedem; vive com o processo. */
    private val escopo by lazy { CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate) }

    val cofre: Cofre by lazy { Cofre.doAparelho(contexto).also { Push.cofre = it } }
    val api: ApiAyanami by lazy { ApiAyanami(cofre).also { Push.api = it } }

    fun pareado(): Boolean = cofre.ler(Cofre.TOKEN) != null

    private val _pcOnline = MutableStateFlow<Boolean?>(null)
    val pcOnline: StateFlow<Boolean?> = _pcOnline.asStateFlow()

    val conectividade: Conectividade by lazy {
        Conectividade.doAparelho(contexto, SaudeVista(api) { _pcOnline.value = it.online.pc }, cofre)
    }

    private val _modelos = MutableStateFlow<File?>(null)

    /** Pasta dos `.onnx` do wake (spec §5.2); `null` = escuta desligada. */
    val modelos: StateFlow<File?> = _modelos.asStateFlow()

    val voz: PipelineVozReal by lazy {
        PipelineVozReal(
            microfone = Gravador(),
            saida = Tocador(contexto, api.http, escopo),
            bip = Bip(),
            novoCodificador = { CodificadorOpus(Random.nextInt()) },
            detector = { modelos.value?.let { WakeWordOnnx.abrir(it) } },
            escopo = escopo,
        )
    }

    val rota: RotaAudio by lazy { RotaAudio(contexto) }

    /** Anel de latência que a tela Diagnóstico lê (A4.4). */
    val medicoes: AnelMedicoes by lazy { AnelMedicoes() }

    val orquestrador: Orquestrador by lazy {
        Orquestrador(
            maquina = maquina,
            voz = voz,
            cliente = api,
            fonte = SseCliente.daApi(api, cofre),
            medicoes = medicoes,
            escopo = escopo,
            cabecalhos = api::cabecalhos,
            vozEmTexto = { vozEmTexto.value },
            rota = { controle.saidaAtual },
            refinar = { e: ErroAyanami -> conectividade.refinar(e) },
            relogio = relogio,
        )
    }

    private val vozEmTexto by lazy { pref(CHAVE_VOZ_EM_TEXTO, false) }
    val escutaAppAberto: StateFlow<Boolean> by lazy { pref(CHAVE_ESCUTA, true) }
    private val saidaAudio by lazy {
        contexto.prefs.data.map { it[CHAVE_SAIDA] ?: SAIDA_AUTO }.stateIn(escopo, SharingStarted.Eagerly, SAIDA_AUTO)
    }

    private fun pref(chave: Preferences.Key<Boolean>, padrao: Boolean): StateFlow<Boolean> =
        contexto.prefs.data.map { it[chave] ?: padrao }.stateIn(escopo, SharingStarted.Eagerly, padrao)

    /** Vive com o processo: o botão do fone chega com a tela fechada. */
    val controle: ControleTelaA by lazy {
        val orq = orquestrador
        val portaTurnos = object : PortaTurnos {
            override fun iniciar() = orq.iniciar()
            override fun aoVisivel() = orq.aoVisivel()
            override fun aoFundo() = orq.aoFundo()
            override fun acordar(gatilho: Gatilho) = orq.acordar(gatilho)
            override fun soltar() = orq.soltar()
            override fun cancelar() = orq.cancelar()
            override fun enviarTexto(texto: String) = orq.enviarTexto(texto)
        }
        val portaRota = object : PortaRota {
            override suspend fun ligar() = rota.ligar()
            override fun soltar() = rota.soltar()
        }
        ControleTelaA(
            maquina = maquina,
            turnos = portaTurnos,
            rota = portaRota,
            fila = FilaTexto(relogio),
            conexao = conectividade.estado,
            bloqueio = UpdateApp.atualizador(contexto).bloqueio,
            escopo = escopo,
            relogio = relogio,
            marcarFalando = SessaoMidia.controle::marcarFalando,
            ligarEscuta = voz::ligarEscuta,
            querEscuta = { escutaAppAberto.value && temMicrofone(contexto) && modelos.value != null },
            verificar = { conectividade.verificar() },
            aoAbrir = ::aoAbrir,
            pareado = ::pareado,
            vigiarRede = { conectividade.registrar(contexto.getSystemService(ConnectivityManager::class.java), escopo) },
        )
    }

    private var ligado = false

    /** Liga a sessão de mídia e a rota. Idempotente: a rotação refaz a raiz. */
    fun ligar() {
        if (ligado) return
        ligado = true
        val c = controle
        SessaoMidia.controle.porta = object : PortaBotao {
            override fun acordar(gatilho: Gatilho) = c.acordar(gatilho)
            override fun pararFala() = voz.pararFala()
        }
        c.iniciar()
        escopo.launch(Dispatchers.IO) { historico.acompanhar(maquina.estado) } // A4.4
        escopo.launch {
            saidaAudio.collect {
                rota.ajuste = if (it == SAIDA_ALTO_FALANTE) AjusteSaida.SEMPRE_ALTO_FALANTE else AjusteSaida.AUTOMATICO
            }
        }
    }

    // --- O que a tela lê e que se confere ao abrir ----------------------------------------------

    private val _tvs = MutableStateFlow<List<String>?>(null)
    val tvs: StateFlow<List<String>?> = _tvs.asStateFlow()

    private val _pacote = MutableStateFlow<RetratoPacote?>(null)
    val pacote: StateFlow<RetratoPacote?> = _pacote.asStateFlow()

    private val retrato: RetratoCache by lazy {
        RetratoCache(contexto.noBackupFilesDir, OrigemAyanami(api), redeMedida = ::redeMedida)
    }

    /** Histórico do dia (R3.7): limpa o de outro dia ao montar e agenda o da meia-noite. A4.4. */
    val historico: Historico by lazy {
        Historico.doAparelho(contexto, relogio).also {
            it.limpar()
            TrabalhoMeiaNoite.agendar(contexto)
        }
    }

    /** Pergunta "baixar pelo 4G?" do `RetratoCache` (bytes), para os Ajustes. A4.4. */
    val perguntaMovel: StateFlow<Long?> get() = retrato.perguntaMovel

    /** "Baixar a arte de novo" (R5.5): confere a versão e baixa, mesmo em rede medida. A4.4. */
    suspend fun baixarArte(): ResultadoRetrato {
        val r = retrato.atualizar(permitirMovel = true)
        _pacote.value = retrato.atual()
        retrato.atualizarModelos(permitirMovel = true)
        _modelos.value = retrato.modelosAtuais()
        controle.reverEscuta()
        return r
    }

    /** Lado do pacote (spec §4.2); a tela informa a altura útil. */
    fun alturaTela(px: Int) {
        retrato.alturaUtilPx = px
    }

    private suspend fun aoAbrir() {
        _pacote.value = retrato.atual()
        _modelos.value = retrato.modelosAtuais()
        controle.reverEscuta()
        semFalha { _tvs.value = api.casaEstado().tvs.map { it.nome } }
        // Em rede medida não baixa e o `RetratoCache` guarda a pergunta (`perguntaMovel`, Ajustes: A4.4).
        semFalha {
            retrato.atualizar(permitirMovel = false)
            _pacote.value = retrato.atual()
        }
        semFalha {
            retrato.atualizarModelos(permitirMovel = false)
            _modelos.value = retrato.modelosAtuais()
            controle.reverEscuta()
        }
    }

    private inline fun semFalha(bloco: () -> Unit) {
        try {
            bloco()
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // Fica o que havia: sem TV ou sem arte a tela mostra o caso da spec §3.3.
        }
    }

    private fun redeMedida(): Boolean {
        val cm = contexto.getSystemService(ConnectivityManager::class.java)
        val cap = cm.getNetworkCapabilities(cm.activeNetwork) ?: return true
        return !cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
    }

    private companion object {
        val CHAVE_VOZ_EM_TEXTO = booleanPreferencesKey("voz_em_texto")
        val CHAVE_ESCUTA = booleanPreferencesKey("escuta_app_aberto")
        val CHAVE_SAIDA = stringPreferencesKey("saida_audio")
        const val SAIDA_AUTO = "auto"
        const val SAIDA_ALTO_FALANTE = "alto_falante"
    }
}
