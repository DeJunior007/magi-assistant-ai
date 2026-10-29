package br.com.dekasis.condessa.rede.logica

/** Estado da conexão (spec §2). Vive no `:rede` porque [ErroAyanami] o usa. dono: A1.2. */
enum class Conexao { OK, SEM_REDE, SEM_TAILSCALE, AYANAMI_FORA, CASA_FORA /* só p/ TV */ }

/**
 * Diagnóstico puro da faixa da tela A (spec §3.3, R9.1). `Conectividade` junta as sondas do aparelho
 * e chama [classificar]; [refinar] troca o `SemConexao(AYANAMI_FORA)` genérico da `ApiAyanami` pelo
 * motivo real quando a sonda já sabe que falta rede ou Tailscale. dono: A1.2.
 */
object Diagnostico {
    /**
     * @param rede alguma rede validada (`NET_CAPABILITY_VALIDATED`)
     * @param vpn há rede `TRANSPORT_VPN` (Tailscale ligado)
     * @param dns o host pareado (`*.ts.net`) resolve
     * @param saude `GET /saude` respondeu 200 em ≤ 4 s
     */
    fun classificar(rede: Boolean, vpn: Boolean, dns: Boolean, saude: Boolean): Conexao = when {
        !rede -> Conexao.SEM_REDE
        !vpn || !dns -> Conexao.SEM_TAILSCALE
        !saude -> Conexao.AYANAMI_FORA
        else -> Conexao.OK
    }

    /** Falha de I/O vira o motivo de [atual] se ele for mais específico que "a Ayanami não respondeu". */
    fun refinar(erro: ErroAyanami, atual: Conexao): ErroAyanami =
        if (erro is ErroAyanami.SemConexao && erro.tipo == Conexao.AYANAMI_FORA &&
            (atual == Conexao.SEM_REDE || atual == Conexao.SEM_TAILSCALE)
        ) {
            ErroAyanami.SemConexao(atual)
        } else {
            erro
        }

    /** Texto da faixa (spec §3.3); `null` = sem faixa. */
    fun faixa(c: Conexao): String? = when (c) {
        Conexao.OK -> null
        Conexao.SEM_REDE -> "Sem internet."
        Conexao.SEM_TAILSCALE -> "Sem conexão com a Ayanami — ligue o Tailscale"
        Conexao.AYANAMI_FORA -> "A Ayanami não respondeu."
        Conexao.CASA_FORA -> "A casa está fora do ar (PC desligado ou magi-casa parado)."
    }
}
