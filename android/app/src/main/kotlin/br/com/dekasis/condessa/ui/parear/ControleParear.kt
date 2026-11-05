package br.com.dekasis.condessa.ui.parear

import br.com.dekasis.condessa.rede.android.Cofre
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.Pareado
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class EstadoParear(
    val endereco: String = "",
    val codigo: String = "",
    val nome: String = RegrasParear.NOME_PADRAO,
    val enviando: Boolean = false,
    val erro: String? = null,
)

/** Validação dos campos da tela Parear (spec §3.4, R6.1–R6.2). Puro. dono: A4.4. */
object RegrasParear {
    const val NOME_PADRAO = "celular-pedro"
    const val EXEMPLO_ENDERECO = "https://ayanami.exemplo.ts.net"

    fun erroEndereco(e: String): String? {
        val t = e.trim()
        if (!t.startsWith("https://", ignoreCase = true)) return "O endereço começa com https://."
        val host = t.substring(8).substringBefore('/').substringBefore(':')
        if (host.isBlank() || '.' !in host || ' ' in host) return "Endereço incompleto (ex.: $EXEMPLO_ENDERECO)."
        return null
    }

    fun erroCodigo(c: String): String? = if (Regex("\\d{6}").matches(c)) null else "O código tem 6 dígitos."

    fun erroNome(n: String): String? = if (n.isBlank()) "Dê um nome ao aparelho." else null

    /** O que o campo do código aceita: só dígitos, até 6. */
    fun soDigitos(c: String): String = c.filter(Char::isDigit).take(6)
}

/**
 * Lógica da tela Parear: valida, troca o código ([trocar] = `ClienteAyanami.trocarCodigo`), confere o
 * token no [cofre] e avisa [aoParear]. Erro vira frase e o código é limpo (é de uso único). dono: A4.4.
 */
class ControleParear(
    private val trocar: suspend (base: String, codigo: String, nome: String) -> Pareado,
    private val cofre: Cofre,
    private val gravarNome: suspend (String) -> Unit,
    private val aoParear: () -> Unit,
) {
    private val _estado = MutableStateFlow(EstadoParear())
    val estado: StateFlow<EstadoParear> = _estado.asStateFlow()

    fun endereco(t: String) = _estado.update { it.copy(endereco = t.trim(), erro = null) }
    fun codigo(t: String) = _estado.update { it.copy(codigo = RegrasParear.soDigitos(t), erro = null) }
    fun nome(t: String) = _estado.update { it.copy(nome = t, erro = null) }

    /** `true` = pareado (token no cofre). */
    suspend fun parear(): Boolean {
        val s = _estado.value
        if (s.enviando) return false
        val invalido = RegrasParear.erroEndereco(s.endereco) ?: RegrasParear.erroCodigo(s.codigo) ?: RegrasParear.erroNome(s.nome)
        if (invalido != null) {
            _estado.update { it.copy(erro = invalido) }
            return false
        }
        _estado.update { it.copy(enviando = true, erro = null) }
        val p = try {
            trocar(s.endereco, s.codigo, s.nome.trim())
        } catch (e: CancellationException) {
            _estado.update { it.copy(enviando = false) }
            throw e
        } catch (e: ErroAyanami) {
            _estado.update { it.copy(enviando = false, codigo = "", erro = e.frase) }
            return false
        } catch (e: Exception) {
            _estado.update { it.copy(enviando = false, codigo = "", erro = "Não consegui falar com a Ayanami.") }
            return false
        }
        // A `ApiAyanami` já grava; o cofre é a fonte de "pareado" (R6.4), então confere aqui.
        if (cofre.ler(Cofre.TOKEN) != p.token) cofre.gravar(Cofre.TOKEN, p.token)
        runCatching { gravarNome(p.nome) }
        _estado.update { it.copy(enviando = false, codigo = "") }
        aoParear()
        return true
    }
}
