package br.com.dekasis.condessa.ui.gaveta

import br.com.dekasis.condessa.rede.logica.AcaoPedido
import br.com.dekasis.condessa.rede.logica.AcaoResultado
import br.com.dekasis.condessa.rede.logica.Card
import br.com.dekasis.condessa.rede.logica.CasaEstado
import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.Pareado
import br.com.dekasis.condessa.rede.logica.Preferencias
import br.com.dekasis.condessa.rede.logica.RetratoVersao
import br.com.dekasis.condessa.rede.logica.Saude
import br.com.dekasis.condessa.rede.logica.TarefaOut
import br.com.dekasis.condessa.rede.logica.TurnoAceito
import br.com.dekasis.condessa.rede.logica.VersaoApp
import java.io.File
import kotlinx.serialization.json.JsonObject

/** Ayanami falsa das telas da gaveta: conta as chamadas; cada teste sobrescreve o que usa. */
open class ClienteGavetaFalso : ClienteAyanami {
    val acoes = ArrayList<Pair<String?, AcaoPedido>>()
    val confirmacoes = ArrayList<Pair<String, Boolean>>()
    val feeds = ArrayList<String?>()
    val cancelados = ArrayList<String>()

    var casa: () -> CasaEstado = { error("casa") }
    var resultadoAcao: () -> AcaoResultado = { AcaoResultado(ok = true, fala = "Feito.") }
    var aoConfirmar: () -> Unit = {}
    var paginas: (String?) -> List<Card> = { emptyList() }
    var lista: () -> List<TarefaOut> = { emptyList() }
    var aoCancelar: () -> Unit = {}
    var serv: () -> JsonObject = { JsonObject(emptyMap()) }
    var saudeR: () -> Saude = { Saude(ok = true, banco = "ok") }

    override suspend fun casaEstado() = casa()
    override suspend fun casaAcao(tv: String?, pedido: AcaoPedido): AcaoResultado {
        acoes += tv to pedido
        return resultadoAcao()
    }
    override suspend fun confirmar(pedido: String, resposta: Boolean) {
        confirmacoes += pedido to resposta
        aoConfirmar()
    }
    override suspend fun feed(antes: String?, n: Int): List<Card> {
        feeds += antes
        return paginas(antes)
    }
    override suspend fun tarefas(estado: String?) = lista()
    override suspend fun cancelarTarefa(id: String) {
        cancelados += id
        aoCancelar()
    }
    override suspend fun servidor() = serv()
    override suspend fun saude() = saudeR()

    override suspend fun trocarCodigo(base: String, codigo: String, nome: String): Pareado = TODO()
    override suspend fun turnoTexto(texto: String): TurnoAceito = TODO()
    override suspend fun turnoAudio(ogg: ByteArray): TurnoAceito = TODO()
    override fun urlAudio(turno: String): String = TODO()
    override suspend fun preferencias(p: Preferencias) = TODO()
    override suspend fun sair() = TODO()
    override suspend fun assinarPush(endpoint: String, p256dh: String, auth: String) = TODO()
    override suspend fun appVersao(): VersaoApp? = TODO()
    override suspend fun baixarApk(destino: File, aPartirDe: Long): Long = TODO()
    override suspend fun retratoVersao(): RetratoVersao? = TODO()
    override suspend fun baixarRetrato(lado: Int, destino: File, aPartirDe: Long): Long = TODO()
    override suspend fun baixarModelos(destino: File): Long = TODO()
}
