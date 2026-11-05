package br.com.dekasis.condessa.ui.tema

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import br.com.dekasis.condessa.R

/** Tokens da spec §3.1. Só tema escuro. dono: A4.2. */
object Cores {
    val fundo0 = Color(0xFF07060B)
    val fundo1 = Color(0xFF120C18)
    val rosa = Color(0xFFF2A7C3)
    val lilas = Color(0xFFB392F0)
    val texto = Color(0xFFEFE9F5)
    val texto2 = Color(0xFF9A90A8)
    val ok = Color(0xFF7EE0A1)
    val aviso = Color(0xFFF0C674)
    val erro = Color(0xFFFF7A8A)
}

private val Inter = FontFamily(
    Font(R.font.inter_regular, FontWeight.Normal),
    Font(R.font.inter_semibold, FontWeight.SemiBold),
)
private val Rajdhani = FontFamily(Font(R.font.rajdhani_semibold, FontWeight.SemiBold))
private val JetBrainsMono = FontFamily(Font(R.font.jetbrains_mono, FontWeight.Medium))

/** Tamanhos em `sp`: respeitam a fonte do sistema (RNF-C8). */
object Estilos {
    val rotulo = TextStyle(fontFamily = Rajdhani, fontWeight = FontWeight.SemiBold, fontSize = 14.sp, letterSpacing = 0.12.em)
    val dica = rotulo.copy(fontSize = 12.sp)
    val estado = TextStyle(fontFamily = JetBrainsMono, fontWeight = FontWeight.Medium, fontSize = 13.sp)
    val legenda = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold, fontSize = 22.sp)
    val falaPedro = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Normal, fontSize = 14.sp)
    val corpo = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Normal, fontSize = 16.sp)
}

@Composable
fun TemaCondessa(conteudo: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = Cores.rosa,
            onPrimary = Cores.fundo0,
            secondary = Cores.lilas,
            background = Cores.fundo0,
            onBackground = Cores.texto,
            surface = Cores.fundo1,
            onSurface = Cores.texto,
            onSurfaceVariant = Cores.texto2,
            error = Cores.erro,
        ),
        content = conteudo,
    )
}
