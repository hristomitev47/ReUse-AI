package bg.reuseai.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Image
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.ApiException
import bg.reuseai.app.data.CATEGORY_LABELS
import bg.reuseai.app.data.ProfileDto
import bg.reuseai.app.data.ScanDto
import bg.reuseai.app.ui.EmptyState
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.ErrorState
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.ItemPhoto
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReCard
import bg.reuseai.app.ui.ScreenScaffold
import bg.reuseai.app.ui.SectionTitle
import bg.reuseai.app.ui.Tag
import bg.reuseai.app.ui.Tone
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.SageSoft
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

@Composable
fun HomePhotoScreen(
    profile: ProfileDto,
    scans: List<ScanDto>,
    analyzing: Boolean,
    scanError: ApiException?,
    onScan: () -> Unit,
    onOpenScan: (ScanDto) -> Unit,
    scansLoading: Boolean,
    scansError: String?,
    scansHasNext: Boolean,
    onReload: () -> Unit,
    onLoadMore: () -> Unit,
    canRetryScan: Boolean,
    onRetryScan: () -> Unit,
) {
    ScreenScaffold {
        ReCard(container = SageSoft) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Mascot(96.dp)
                Column {
                    Text("Майстор Ежко", fontSize = 12.sp, color = ForestSage, style = MaterialTheme.typography.labelSmall)
                    Text("Здравей, ${profile.displayName.substringBefore(' ')}!", style = MaterialTheme.typography.headlineMedium, fontSize = 20.sp, color = TextPrimary)
                    Text("Хайде да дадем втори живот на нещо днес.", style = MaterialTheme.typography.bodyMedium, color = TextMuted)
                }
            }
        }

        ReCard(container = ForestSage) {
            Icon(Icons.Filled.CameraAlt, null, tint = CardSurface, modifier = Modifier.size(32.dp))
            Text("Снимай вещ с AI", style = MaterialTheme.typography.titleMedium, color = CardSurface, fontSize = 18.sp)
            Text(
                "Разбери от какво е направена, може ли да се поправи и какво да правиш с нея.",
                style = MaterialTheme.typography.bodyMedium, color = CardSurface.copy(alpha = 0.85f),
            )
            Row(Modifier.padding(top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                if (analyzing) {
                    CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp, color = CardSurface)
                    Text("  Майстор Ежко разглежда вещта…", color = CardSurface, fontSize = 13.sp)
                }
            }
            if (!analyzing) ReButton("Снимай или избери снимка", onClick = onScan, filled = false)
        }

        if (scanError != null) {
            ErrorBox(if (scanError.aiNotConfigured) "AI зрението още не е настроено. ${scanError.message}" else scanError.message)
            if (canRetryScan && !analyzing) ReButton("Опитай пак със същата снимка", onClick = onRetryScan, filled = false)
        }

        SectionTitle("Последни сканирания")
        if (scansError != null) ErrorState(scansError, onReload)
        if (scansLoading && scans.isEmpty()) LoadingState("Зареждам сканиранията ти…")
        if (!scansLoading && scans.isEmpty() && scansError == null) {
            EmptyState("Още няма сканирани вещи", "Натисни „Снимай“ и Майстор Ежко ще ти покаже идеи за ремонт и преправяне.")
        }
        scans.forEach { s ->
            ReCard(onClick = { onOpenScan(s) }) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ItemPhoto(s.photoUrl, Icons.Filled.Image, 52.dp)
                    Column(Modifier.weight(1f)) {
                        Text(s.title, fontSize = 14.sp, style = MaterialTheme.typography.titleMedium)
                        Text(
                            (s.repairability?.let { "Ремонтируемост $it/10 · " } ?: "") + (CATEGORY_LABELS[s.category] ?: "Други"),
                            fontSize = 12.sp, color = TextMuted,
                        )
                    }
                    Tag(if ((s.repairability ?: 0) >= 7) "Поправи" else "Преправи", if ((s.repairability ?: 0) >= 7) Tone.Clay else Tone.Sage)
                }
            }
        }

        if (scansHasNext) ReButton("Покажи още", onClick = onLoadMore, filled = false, loading = scansLoading)

        ReCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Icon(Icons.Filled.Build, null, tint = ForestSage)
                Text("Съвет: снимай на дневна светлина — AI разпознава материала по-точно.", fontSize = 13.sp, color = TextMuted)
            }
        }
    }
}
