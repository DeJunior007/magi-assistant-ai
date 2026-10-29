package br.com.dekasis.condessa.rede.android

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.Conexao
import br.com.dekasis.condessa.rede.logica.Diagnostico
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import java.net.InetAddress
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeoutOrNull
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/** O que o aparelho sabe da rede; [SondasAndroid] no app, falsas nos testes. */
interface Sondas {
    /** Alguma rede com internet validada. */
    fun rede(): Boolean

    /** Alguma rede `TRANSPORT_VPN` (o Tailscale). */
    fun vpn(): Boolean

    /** O host pareado resolve (MagicDNS do `.ts.net` só funciona com o Tailscale ligado). */
    suspend fun dns(host: String): Boolean
}

/**
 * Saúde da conexão com a Ayanami (spec §3.3, R9.1–R9.2): [verificar] junta rede, VPN, DNS do host e
 * `GET /saude` (4 s, na `ApiAyanami`) e publica em [estado]. Quem chama: ao abrir, ao voltar ao 1º
 * plano, [vigiar] (a cada 30 s enquanto a tela A está visível — quem coleta cancela ao sair) e
 * [registrar] (`NetworkCallback.onAvailable/onLost`). Sem rede ou VPN, nem tenta o `/saude`. dono: A1.2.
 */
class Conectividade(
    private val sondas: Sondas,
    private val cliente: ClienteAyanami,
    private val host: () -> String?,
    private val dormir: suspend (Long) -> Unit = { delay(it) },
) {
    companion object {
        const val PERIODO_MS = 30_000L
        const val DNS_MS = 4_000L

        /** Puro (CA-M7); ver [Diagnostico.classificar]. */
        fun classificar(rede: Boolean, vpn: Boolean, dns: Boolean, saude: Boolean): Conexao =
            Diagnostico.classificar(rede, vpn, dns, saude)

        /** Com as sondas do `ConnectivityManager` e o host da base pareada do [cofre]. */
        fun doAparelho(context: Context, cliente: ClienteAyanami, cofre: Cofre): Conectividade = Conectividade(
            SondasAndroid(context),
            cliente,
            host = { cofre.ler(Cofre.BASE)?.toHttpUrlOrNull()?.host },
        )
    }

    private val estadoMut = MutableStateFlow(Conexao.OK)
    val estado: StateFlow<Conexao> = estadoMut.asStateFlow()
    private val uma = Mutex()

    /** Diagnostica agora (verificações concorrentes viram uma de cada vez). */
    suspend fun verificar(): Conexao = uma.withLock {
        val c = diagnosticar()
        estadoMut.value = c
        c
    }

    private suspend fun diagnosticar(): Conexao {
        val rede = sondas.rede()
        if (!rede) return classificar(rede = false, vpn = false, dns = false, saude = false)
        val vpn = sondas.vpn()
        if (!vpn) return classificar(rede = true, vpn = false, dns = false, saude = false)
        val h = host()
        val dns = h == null || sondas.dns(h)
        if (!dns) return classificar(rede = true, vpn = true, dns = false, saude = false)
        val saude = try {
            cliente.saude().ok
        } catch (e: ErroAyanami) {
            false
        }
        return classificar(rede = true, vpn = true, dns = true, saude = saude)
    }

    /** Laço da tela visível: verifica e dorme 30 s; não retorna (cancela-se o coletor). */
    suspend fun vigiar(): Nothing {
        while (true) {
            verificar()
            dormir(PERIODO_MS)
        }
    }

    /** Troca o `SemConexao(AYANAMI_FORA)` da `ApiAyanami` pelo motivo atual (SEM_REDE/SEM_TAILSCALE). */
    fun refinar(erro: ErroAyanami): ErroAyanami = Diagnostico.refinar(erro, estado.value)

    /** `NetworkCallback` na rede padrão; devolve quem desregistra. */
    fun registrar(cm: ConnectivityManager, escopo: CoroutineScope): () -> Unit {
        val cb = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                escopo.launch { verificar() }
            }

            override fun onLost(network: Network) {
                escopo.launch { verificar() }
            }
        }
        cm.registerDefaultNetworkCallback(cb)
        return { runCatching { cm.unregisterNetworkCallback(cb) } }
    }
}

/** [Sondas] pelo `ConnectivityManager` (precisa de `ACCESS_NETWORK_STATE`). */
class SondasAndroid(context: Context) : Sondas {
    private val cm = context.getSystemService(ConnectivityManager::class.java)

    @Suppress("DEPRECATION") // allNetworks: a VPN e a rede física são redes separadas
    private fun capacidades(): List<NetworkCapabilities> =
        cm.allNetworks.mapNotNull { cm.getNetworkCapabilities(it) }

    override fun rede(): Boolean = capacidades().any {
        it.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
            it.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }

    override fun vpn(): Boolean = capacidades().any { it.hasTransport(NetworkCapabilities.TRANSPORT_VPN) }

    override suspend fun dns(host: String): Boolean = withTimeoutOrNull(Conectividade.DNS_MS) {
        runCatching { runInterruptible(Dispatchers.IO) { InetAddress.getAllByName(host).isNotEmpty() } }
            .getOrDefault(false)
    } ?: false
}
