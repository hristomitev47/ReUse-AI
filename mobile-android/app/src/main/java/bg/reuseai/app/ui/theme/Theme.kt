package bg.reuseai.app.ui.theme

import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

private val ReUseTypography = Typography(
    headlineMedium = TextStyle(fontWeight = FontWeight.ExtraBold, fontSize = 24.sp, lineHeight = 30.sp),
    titleMedium = TextStyle(fontWeight = FontWeight.Bold, fontSize = 16.sp, lineHeight = 22.sp),
    bodyMedium = TextStyle(fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 20.sp),
    labelSmall = TextStyle(fontWeight = FontWeight.Medium, fontSize = 11.sp, lineHeight = 14.sp),
)

@Composable
fun ReUseTheme(dark: Boolean = false, content: @Composable () -> Unit) {
    val p = if (dark) DarkPalette else LightPalette
    val scheme = if (dark) {
        darkColorScheme(
            primary = p.sage, onPrimary = p.linen, secondary = p.terracotta, background = p.linen, onBackground = p.text,
            surface = p.card, onSurface = p.text, surfaceVariant = p.secondary, onSurfaceVariant = p.muted, outline = p.border,
        )
    } else {
        lightColorScheme(
            primary = p.sage, onPrimary = p.card, secondary = p.terracotta, background = p.linen, onBackground = p.text,
            surface = p.card, onSurface = p.text, surfaceVariant = p.secondary, onSurfaceVariant = p.muted, outline = p.border,
        )
    }
    CompositionLocalProvider(LocalPalette provides p, LocalContentColor provides p.text) {
        MaterialTheme(colorScheme = scheme, typography = ReUseTypography, content = content)
    }
}
