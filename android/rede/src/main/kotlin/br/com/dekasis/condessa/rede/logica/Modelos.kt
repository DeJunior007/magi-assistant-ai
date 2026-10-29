package br.com.dekasis.condessa.rede.logica

import java.io.File
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

// Contratos da spec §2 (`:rede`) e corpos da Ayanami §2.2 / spec §9. dono: A1.1.
// Campo obrigatório = sem valor padrão (desserialização estrita); campo desconhecido é ignorado.

/** O `Json` de toda a `:rede`: ignora campo extra (aditivo, RNF-C7), não ignora campo faltando. */
val JsonAyanami: Json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    encodeDefaults = true
}

@Serializable
data class FilaSaude(val todo: Int = 0, val doing: Int = 0, @SerialName("failed_24h") val falhas24h: Int = 0)

@Serializable
data class OnlineSaude(val pc: Boolean = false, val casa: Boolean = false, val celulares: Int = 0)

@Serializable
data class VersaoSaude(val versao: JsonElement? = null)

/** `GET /saude` (Ayanami §2.2, + `app`/`retrato` da spec §9.2–§9.3). */
@Serializable
data class Saude(
    val ok: Boolean,
    val banco: String,
    val fila: Map<String, FilaSaude> = emptyMap(),
    val workers: Map<String, String?> = emptyMap(),
    val online: OnlineSaude = OnlineSaude(),
    val app: VersaoSaude? = null,
    val retrato: VersaoSaude? = null,
)

/** `201` de `POST /v1/pareamento/trocar`; a base não vem no corpo (é a que o app usou). */
@Serializable
data class Pareado(val token: String, val nome: String, val escopos: List<String>)

/** `202` de `POST /v1/turno`; `modo` = `"pc"` | `"nuvem"`. */
@Serializable
data class TurnoAceito(val turno: String, val modo: String)

/** Corpo do `turno.fim` (SSE) e do `GET /v1/turno/{id}`; `ouvido` é aditivo (DSC5). */
@Serializable
data class TurnoFim(
    val turno: String,
    val ok: Boolean,
    val texto: String = "",
    val fala: String = "",
    val cards: List<JsonObject> = emptyList(),
    val expressao: String? = null,
    val audio: Boolean = false,
    val erro: String? = null,
    val ouvido: String = "",
)

@Serializable
data class TvInfo(
    val id: String,
    val nome: String,
    val driver: String,
    val apelidos: List<String> = emptyList(),
    val caps: List<String> = emptyList(),
    val entradas: List<String> = emptyList(),
    val apps: List<String> = emptyList(),
    val padrao: Boolean = false,
)

@Serializable
data class AppInfo(val id: String, val nome: String, val apelidos: List<String> = emptyList())

@Serializable
data class EstadoTv(
    val id: String,
    val nome: String,
    val driver: String,
    val online: Boolean,
    val ligada: Boolean? = null,
    val app: String? = null,
    val volume: Int? = null,
    val mudo: Boolean? = null,
    val entrada: String? = null,
    val visto: String? = null,
)

/** `GET /v1/casa/estado`. */
@Serializable
data class CasaEstado(
    val online: Boolean,
    val visto: String?,
    val tvs: List<TvInfo>,
    val estados: List<EstadoTv>,
    val apps: List<AppInfo>,
)

/** `ActionRequest` serializável; `slots` = pares `[nome, valor]`. */
@Serializable
data class AcaoPedido(
    val intent: String,
    val slots: List<List<String>> = emptyList(),
    val texto: String = "",
    val confirmed: Boolean = false,
    val args: JsonObject = JsonObject(emptyMap()),
)

/** `200` de `POST /v1/casa/acao`; o `202` `{"confirma":ulid}` vira `confirma` preenchido e `ok=false`. */
@Serializable
data class AcaoResultado(
    val ok: Boolean,
    val fala: String = "",
    val motivo: String? = null,
    @SerialName("precisa_confirmar") val precisaConfirmar: Boolean = false,
    val perigosa: Boolean = false,
    val dados: JsonObject = JsonObject(emptyMap()),
    val confirma: String? = null,
)

/** Item de `GET /v1/feed`; `tipo` = `noticia` | `tarefa` | `lembrete`. */
@Serializable
data class Card(
    val tipo: String,
    val titulo: String,
    val resumo: String = "",
    val ts: String,
    val ref: String? = null,
)

@Serializable
data class ResultadoTarefa(val texto: String? = null, val dados: JsonElement? = null)

/** `TarefaOut` da Ayanami §2.2. */
@Serializable
data class TarefaOut(
    val id: String,
    val tipo: String,
    val titulo: String,
    val estado: String,
    val progresso: Int?,
    val frase: String?,
    val origem: String,
    val criada: String,
    val atualizada: String,
    val resultado: ResultadoTarefa?,
    val erro: String?,
)

/** Corpo de `PUT /v1/dispositivo/preferencias` (§16.1 da Ayanami). */
@Serializable
data class Preferencias(
    val push: Boolean = true,
    @SerialName("push_com_pc") val pushComPc: Boolean = false,
    val silencio: String = "",
    @SerialName("tv_padrao") val tvPadrao: String? = null,
    @SerialName("voz_em_texto") val vozEmTexto: Boolean = false,
)

@Serializable
data class ArquivoRetrato(val sha256: String, val bytes: Long)

/** `GET /v1/retrato/versao` (spec §9.3); chaves de `pacotes` = lado em texto (`"512"`). */
@Serializable
data class RetratoVersao(
    val versao: String,
    val lados: List<Int>,
    val pacotes: Map<String, ArquivoRetrato>,
    val modelos: ArquivoRetrato?,
    val gerando: Boolean,
)

/** `versao.json` (spec §7/§9.2). */
@Serializable
data class VersaoApp(
    val versionCode: Int,
    val versionName: String,
    val sha256: String,
    val bytes: Long,
    val minimo: Int,
    val notas: String,
    val publicado: String,
    @SerialName("cert_sha256") val certSha256: String,
)

/** Sinal para a UI: 401 apagou o token (CA-M4). */
sealed interface AvisoSessao {
    data object IrParaParear : AvisoSessao
}

/** R9.5: toda falha vira frase pt-BR. */
sealed class ErroAyanami(val frase: String) : Exception(frase) {
    /** 401 → apaga o token. */
    class NaoAutorizado : ErroAyanami("O aparelho saiu da Ayanami; pareie de novo.")
    class Http(val status: Int, val codigo: String, frase: String) : ErroAyanami(frase)
    class SemConexao(val tipo: Conexao) : ErroAyanami("Sem conexão com a Ayanami.")

    // Só a frase: nada de stack trace na UI nem no log.
    override fun fillInStackTrace(): Throwable = this
    override fun toString(): String = frase

    companion object {
        /** Frase pt-BR para um status ≥ 400 que não é 401; `codigo` = `{"erro":…}` do corpo ou `""`. */
        fun frase(status: Int, codigo: String): String = when (codigo) {
            "casa_offline" -> "A casa está desligada da Ayanami."
            "tempo_esgotado" -> "A casa não respondeu a tempo."
            "gerando" -> "O retrato ainda está sendo gerado; tenta daqui a pouco."
            "sem_versao" -> "Ainda não há versão do app na Ayanami."
            "sem_retrato" -> "Ainda não há retrato na Ayanami."
            "mesma_versao" -> "Essa versão já está na Ayanami."
            else -> when (status) {
                400 -> "Código errado ou expirado."
                403 -> "Este aparelho não tem permissão para isso."
                404 -> "Não encontrei isso na Ayanami."
                409 -> "Isso já foi feito ou o nome já está em uso."
                410 -> "Isso expirou."
                413 -> "Ficou grande demais (o áudio vai até 15 s)."
                415 -> "A Ayanami não aceitou esse formato de áudio."
                416 -> "O download se perdeu; vou recomeçar."
                422 -> "A Ayanami não entendeu o pedido."
                429 -> "Muitos pedidos seguidos; tenta daqui a pouco."
                503 -> "A Ayanami está indisponível agora."
                504 -> "A Ayanami demorou demais para responder."
                in 500..599 -> "A Ayanami teve um problema; tenta de novo."
                else -> "A Ayanami recusou o pedido."
            }
        }
    }
}

/** `ApiAyanami` implementa (A1.1). */
interface ClienteAyanami {
    /** Timeout 4 s. */
    suspend fun saude(): Saude
    suspend fun trocarCodigo(base: String, codigo: String, nome: String): Pareado
    suspend fun turnoTexto(texto: String): TurnoAceito
    /** `audio/ogg;codecs=opus`. */
    suspend fun turnoAudio(ogg: ByteArray): TurnoAceito
    /** ExoPlayer + OkHttpDataSource. */
    fun urlAudio(turno: String): String
    suspend fun confirmar(pedido: String, resposta: Boolean)
    suspend fun casaEstado(): CasaEstado
    suspend fun casaAcao(tv: String?, pedido: AcaoPedido): AcaoResultado
    suspend fun feed(antes: String?, n: Int = 30): List<Card>
    suspend fun tarefas(estado: String? = null): List<TarefaOut>
    suspend fun cancelarTarefa(id: String)
    suspend fun servidor(): JsonObject
    suspend fun preferencias(p: Preferencias)
    suspend fun sair()
    suspend fun assinarPush(endpoint: String, p256dh: String, auth: String)
    /** 404 → null. */
    suspend fun appVersao(): VersaoApp?
    /** Com `Range`. */
    suspend fun baixarApk(destino: File, aPartirDe: Long): Long
    suspend fun retratoVersao(): RetratoVersao?
    suspend fun baixarRetrato(lado: Int, destino: File, aPartirDe: Long): Long
    suspend fun baixarModelos(destino: File): Long
}

/** Relógio injetável (spec §13); `RelogioFalso` nos `testFixtures`. */
fun interface Relogio {
    fun agoraMs(): Long
}
