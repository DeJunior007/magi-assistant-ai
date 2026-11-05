package br.com.dekasis.condessa

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** O que o `Intent` pede ao abrir (spec §5.4). dono: A3.3. */
enum class AcaoInicial {
    NENHUMA,

    /** `VOICE_COMMAND` do fone: abre em `OUVINDO` (`Acordar(VOICE_COMMAND)`). */
    OUVIR;

    companion object {
        /** Reabrir pela lista de recentes repete o `Intent` antigo e não pode ligar o microfone. */
        fun de(acao: String?, daLista: Boolean): AcaoInicial =
            if (acao == Intent.ACTION_VOICE_COMMAND && !daLista) OUVIR else NENHUMA
    }
}

/** Única Activity. `setContent`: dono A4.2; `AcaoInicial` do `Intent`: dono A3.3. */
class MainActivity : ComponentActivity() {
    private val _acaoInicial = MutableStateFlow(AcaoInicial.NENHUMA)

    /** A tela A observa e chama [consumirAcaoInicial] ao atender. */
    val acaoInicial: StateFlow<AcaoInicial> = _acaoInicial.asStateFlow()

    fun consumirAcaoInicial() {
        _acaoInicial.value = AcaoInicial.NENHUMA
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Recriada (rotação) o Intent é o mesmo: já foi tratado.
        if (savedInstanceState == null) tratarIntent(intent)
        enableEdgeToEdge()
        setContent {
            Box(Modifier.fillMaxSize().background(Color(0xFF07060B)), contentAlignment = Alignment.Center) {
                Text("Condessa", color = Color(0xFFEFE9F5))
            }
        }
    }

    /** `singleTask`: com o app aberto o `VOICE_COMMAND` chega aqui. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        tratarIntent(intent)
    }

    /** Sobre o bloqueio só o turno pedido pelo fone: ao sair de cena, o app volta para trás da tela bloqueada. */
    override fun onStop() {
        super.onStop()
        if (isChangingConfigurations) return
        setShowWhenLocked(false)
        setTurnScreenOn(false)
    }

    private fun tratarIntent(intent: Intent) {
        val daLista = intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0
        if (AcaoInicial.de(intent.action, daLista) != AcaoInicial.OUVIR) return
        setShowWhenLocked(true)
        setTurnScreenOn(true)
        _acaoInicial.value = AcaoInicial.OUVIR
    }
}
