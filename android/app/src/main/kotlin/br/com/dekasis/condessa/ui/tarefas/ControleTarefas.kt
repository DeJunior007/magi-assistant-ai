package br.com.dekasis.condessa.ui.tarefas

import br.com.dekasis.condessa.rede.logica.ClienteAyanami
import br.com.dekasis.condessa.rede.logica.ErroAyanami
import br.com.dekasis.condessa.rede.logica.TarefaOut
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class EstadoTarefas(
    val tarefas: List<TarefaOut> = emptyList(),
    val carregando: Boolean = true,
    val aviso: String? = null,
)

data class GrupoTarefas(val estado: String, val rotulo: String, val tarefas: List<TarefaOut>)

/** Tarefas (R5.3): lista por estado, progresso, detalhe e cancelar (`DELETE`). dono: A4.3. */
class ControleTarefas(private val cliente: ClienteAyanami) {
    private val _estado = MutableStateFlow(EstadoTarefas())
    val estado: StateFlow<EstadoTarefas> = _estado.asStateFlow()

    suspend fun carregar() {
        _estado.update { it.copy(carregando = true) }
        try {
            val lista = cliente.tarefas()
            _estado.update { it.copy(tarefas = lista, carregando = false) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _estado.update { it.copy(carregando = false, aviso = fraseDe(e)) }
        }
    }

    /** Detalhe da rota `tarefas/{id}` (o cliente não tem `GET /v1/tarefas/{id}`: vem da lista). */
    fun detalhe(id: String): TarefaOut? = _estado.value.tarefas.firstOrNull { it.id == id }

    suspend fun cancelar(id: String) {
        try {
            cliente.cancelarTarefa(id)
            _estado.update { it.copy(aviso = "Cancelando.") }
        } catch (e: CancellationException) {
            throw e
        } catch (e: ErroAyanami.Http) {
            _estado.update { it.copy(aviso = if (e.status == 409) JA_TERMINOU else e.frase) }
        } catch (e: Exception) {
            _estado.update { it.copy(aviso = fraseDe(e)) }
        }
        carregar()
    }

    companion object {
        const val JA_TERMINOU = "Essa tarefa já terminou."

        /** Estados da Ayanami §3 (`na_fila|rodando|ok|falhou|cancelada`), na ordem da tela. */
        private val ORDEM = listOf(
            "rodando" to "Rodando",
            "na_fila" to "Na fila",
            "ok" to "Prontas",
            "falhou" to "Falharam",
            "cancelada" to "Canceladas",
        )

        fun porEstado(lista: List<TarefaOut>): List<GrupoTarefas> {
            val conhecidos = ORDEM.map { it.first }.toSet()
            val grupos = ORDEM.mapNotNull { (est, rot) ->
                lista.filter { it.estado == est }.takeIf { it.isNotEmpty() }?.let { GrupoTarefas(est, rot, it) }
            }
            val outros = lista.filter { it.estado !in conhecidos }
            return if (outros.isEmpty()) grupos else grupos + GrupoTarefas("outros", "Outras", outros)
        }

        fun podeCancelar(t: TarefaOut) = t.estado == "na_fila" || t.estado == "rodando"

        /** 0..1 para a barra; sem progresso → `null` (barra indeterminada só em `rodando`). */
        fun fracao(t: TarefaOut): Float? = t.progresso?.coerceIn(0, 100)?.div(100f)

        private fun fraseDe(e: Exception) = (e as? ErroAyanami)?.frase ?: "Não consegui falar com a Ayanami."
    }
}
