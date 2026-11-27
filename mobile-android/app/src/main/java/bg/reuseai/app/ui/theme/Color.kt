package bg.reuseai.app.ui.theme

import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** Палитра на темата. „Дневен лен“ (Warm Linen) и „Нощен мъх“ (Dark Moss). */
data class Palette(
    val linen: Color,
    val card: Color,
    val secondary: Color,
    val border: Color,
    val sage: Color,
    val sageSoft: Color,
    val terracotta: Color,
    val terracottaSoft: Color,
    val text: Color,
    val muted: Color,
    val amberSoft: Color,
    val amberText: Color,
    val dark: Boolean,
)

val LightPalette = Palette(
    linen = Color(0xFFF5F6F0), card = Color(0xFFFCFDF9), secondary = Color(0xFFE8EDE3), border = Color(0xFFDCE2D5),
    sage = Color(0xFF3B6E52), sageSoft = Color(0xFFDFEADF), terracotta = Color(0xFFC27852), terracottaSoft = Color(0xFFF3E3D8),
    text = Color(0xFF1F2922), muted = Color(0xFF5B675E), amberSoft = Color(0xFFF3ECD2), amberText = Color(0xFF6B5A1C), dark = false,
)

val DarkPalette = Palette(
    linen = Color(0xFF1A211C), card = Color(0xFF232D26), secondary = Color(0xFF2C382F), border = Color(0xFF34413A),
    sage = Color(0xFF7FB394), sageSoft = Color(0xFF2A3B30), terracotta = Color(0xFFD48C68), terracottaSoft = Color(0xFF3A2D25),
    text = Color(0xFFE4EADF), muted = Color(0xFFA2AFA5), amberSoft = Color(0xFF3A3520), amberText = Color(0xFFE6D58A), dark = true,
)

val LocalPalette = staticCompositionLocalOf { LightPalette }

// Достъп по познатите имена — следват активната тема.
val Linen: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.linen
val CardSurface: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.card
val Secondary: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.secondary
val Border: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.border
val ForestSage: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.sage
val SageSoft: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.sageSoft
val Terracotta: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.terracotta
val TerracottaSoft: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.terracottaSoft
val TextPrimary: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.text
val TextMuted: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.muted
val AmberSoft: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.amberSoft
val AmberText: Color @Composable @ReadOnlyComposable get() = LocalPalette.current.amberText
