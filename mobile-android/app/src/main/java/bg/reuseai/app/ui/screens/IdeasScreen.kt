package bg.reuseai.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.Recycling
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.CATEGORY_LABELS
import bg.reuseai.app.data.ScanDto
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.ItemPhoto
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReCard
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.ScreenScaffold
import bg.reuseai.app.ui.SectionTitle
import bg.reuseai.app.ui.Tag
import bg.reuseai.app.ui.Tone
import bg.reuseai.app.ui.theme.AmberSoft
import bg.reuseai.app.ui.theme.AmberText
import bg.reuseai.app.ui.theme.Border
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.Secondary
import bg.reuseai.app.ui.theme.Terracotta
import bg.reuseai.app.ui.theme.TerracottaSoft
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun IdeasScreen(
    scan: ScanDto?,
    userTools: List<String>,
    selectedIdeaId: String?,
    onSelectIdea: (String) -> Unit,
    shareBusy: Boolean,
    shareMessage: String?,
    onShare: (String) -> Unit,
    onScan: () -> Unit,
) {
    ScreenScaffold {
        if (scan == null) {
            Column(Modifier.fillMaxWidth().padding(top = 32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Mascot(120.dp)
                Text("Още няма сканирана вещ", style = MaterialTheme.typography.titleMedium, color = TextPrimary)
                Text("Снимай вещ и Майстор Ежко ще ти покаже идеи за ремонт и преправяне.", fontSize = 13.sp, color = TextMuted)
                ReButton("Снимай вещ", onClick = onScan)
            }
            return@ScreenScaffold
        }

        val upcycle = scan.ideas.filter { it.kind == "upcycle" }
        val repair = scan.ideas.firstOrNull { it.kind == "repair" }
        var caption by remember(scan.id) { mutableStateOf("") }

        ReCard {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                ItemPhoto(scan.photoUrl, Icons.Filled.Image, 80.dp, clay = true)
                Column {
                    Text(scan.title, style = MaterialTheme.typography.titleMedium, color = TextPrimary)
                    Text(CATEGORY_LABELS[scan.category] ?: "Други", fontSize = 12.sp, color = TextMuted)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp), modifier = Modifier.padding(top = 8.dp)) {
                        scan.materials.forEach { Tag(it, Tone.Neutral) }
                    }
                }
            }
        }

        if (!scan.aiSummary.isNullOrBlank()) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.Top) {
                Mascot(44.dp)
                Text(
                    scan.aiSummary, fontSize = 14.sp, color = TextPrimary,
                    modifier = Modifier.clip(RoundedCornerShape(4.dp, 18.dp, 18.dp, 18.dp)).background(CardSurface)
                        .border(1.dp, Border, RoundedCornerShape(4.dp, 18.dp, 18.dp, 18.dp)).padding(12.dp),
                )
            }
        }

        ReCard {
            val score = scan.repairability ?: 0
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Ремонтируемост", style = MaterialTheme.typography.titleMedium, fontSize = 14.sp)
                Text("$score/10", style = MaterialTheme.typography.headlineMedium, fontSize = 22.sp, color = ForestSage)
            }
            Box(Modifier.padding(top = 8.dp).fillMaxWidth().height(10.dp).clip(CircleShape).background(Secondary)) {
                Box(Modifier.fillMaxWidth((score / 10f).coerceIn(0.02f, 1f)).height(10.dp).clip(CircleShape).background(ForestSage))
            }
            scan.safetyFlags.forEach { flag ->
                Row(
                    Modifier.padding(top = 10.dp).fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(AmberSoft).padding(10.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Icon(Icons.Filled.Warning, null, tint = AmberText, modifier = Modifier.size(18.dp))
                    Text(flag, fontSize = 12.sp, color = AmberText)
                }
            }
        }

        if (upcycle.isNotEmpty()) {
            SectionTitle("3 идеи за преправяне")
            upcycle.forEachIndexed { i, idea ->
                val selected = idea.id == selectedIdeaId
                ReCard(
                    container = if (selected) TerracottaSoft else CardSurface,
                    onClick = { onSelectIdea(idea.id) },
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(
                            "${i + 1}", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = Terracotta,
                            modifier = Modifier.clip(CircleShape).background(TerracottaSoft).padding(horizontal = 9.dp, vertical = 4.dp),
                        )
                        Column(Modifier.weight(1f)) {
                            Text(idea.title, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, color = TextPrimary)
                            if (!idea.description.isNullOrBlank()) Text(idea.description, fontSize = 12.sp, color = TextMuted)
                            Row(Modifier.padding(top = 6.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                idea.estMinutes?.let { Tag("$it мин", Tone.Neutral) }
                                Tag(when (idea.difficulty) { "hard" -> "Трудно"; "medium" -> "Средно"; else -> "Лесно" }, Tone.Sage)
                            }
                        }
                    }
                }
            }
        }

        if (repair != null && repair.steps.isNotEmpty()) {
            SectionTitle("Лесни стъпки за ремонт")
            ReCard {
                Text("Отбелязани са стъпките, за които ти липсва инструмент.", fontSize = 12.sp, color = TextMuted)
                repair.steps.forEachIndexed { i, s ->
                    val missing = s.tool != null && userTools.none { it.equals(s.tool, ignoreCase = true) }
                    Row(Modifier.padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(
                            "${i + 1}", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = CardSurface,
                            modifier = Modifier.clip(CircleShape).background(if (missing) TextMuted else ForestSage).padding(horizontal = 8.dp, vertical = 3.dp),
                        )
                        Column {
                            Text(s.text, fontSize = 14.sp, color = TextPrimary)
                            if (s.tool != null) Text(if (missing) "Нужно: ${s.tool} (нямаш)" else "Инструмент: ${s.tool}", fontSize = 11.sp, color = if (missing) Terracotta else TextMuted)
                        }
                    }
                }
            }
        }

        if (!scan.disposalTip.isNullOrBlank()) {
            ReCard(container = Secondary) {
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Icon(Icons.Filled.Recycling, null, tint = ForestSage)
                    Text(scan.disposalTip, fontSize = 13.sp, color = TextMuted)
                }
            }
        }

        if (upcycle.isNotEmpty()) {
            ReField(caption, { caption = it.take(500) }, "Кажи нещо за идеята (по желание)", singleLine = false)
            if (shareMessage != null) ErrorBox(shareMessage)
            ReButton("Публикувай идеята в Хъба", onClick = { onShare(caption) }, clay = true, enabled = selectedIdeaId != null, loading = shareBusy)
        }
    }
}
