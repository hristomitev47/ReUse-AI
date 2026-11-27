package bg.reuseai.app.ui.screens

import androidx.compose.foundation.background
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Air
import androidx.compose.material.icons.filled.Eco
import androidx.compose.material.icons.filled.LocalFireDepartment
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Savings
import androidx.compose.material.icons.filled.Verified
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
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.ProfileDto
import bg.reuseai.app.data.ProfileUpdate
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReCard
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.ScreenScaffold
import bg.reuseai.app.ui.SectionTitle
import bg.reuseai.app.ui.Tag
import bg.reuseai.app.ui.Tone
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.SageSoft
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

private fun levelName(level: Int) = when {
    level >= 5 -> "Пазител на кръга"
    level == 4 -> "Майстор на вещите"
    level == 3 -> "Поправяч"
    level == 2 -> "Търсач на идеи"
    else -> "Начинаещ еко-герой"
}

@Composable
private fun Stat(icon: ImageVector, value: String, label: String, modifier: Modifier) {
    ReCard(modifier = modifier) {
        Icon(icon, null, tint = ForestSage, modifier = Modifier.size(22.dp))
        Text(value, style = MaterialTheme.typography.headlineMedium, fontSize = 22.sp, color = TextPrimary, modifier = Modifier.padding(top = 6.dp))
        Text(label, fontSize = 11.sp, color = TextMuted)
    }
}

private fun fmt(d: Double) = if (d % 1.0 == 0.0) d.toInt().toString() else String.format(java.util.Locale("bg"), "%.1f", d)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ProfileScreen(
    profile: ProfileDto,
    busy: Boolean,
    message: String?,
    onSave: (ProfileUpdate) -> Unit,
    onSettings: () -> Unit,
    onLogout: () -> Unit,
) {
    var editing by remember { mutableStateOf(false) }
    var name by remember(profile) { mutableStateOf(profile.displayName) }
    var city by remember(profile) { mutableStateOf(profile.city) }
    var hood by remember(profile) { mutableStateOf(profile.neighborhood.orEmpty()) }
    var bio by remember(profile) { mutableStateOf(profile.bio.orEmpty()) }
    var tools by remember(profile) { mutableStateOf(profile.tools) }

    ScreenScaffold {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            Text(
                profile.displayName.split(" ").take(2).joinToString("") { it.take(1).uppercase() }, color = CardSurface, fontSize = 22.sp,
                style = MaterialTheme.typography.headlineMedium,
                modifier = Modifier.clip(CircleShape).background(ForestSage).padding(horizontal = 16.dp, vertical = 18.dp),
            )
            Column {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(profile.displayName, style = MaterialTheme.typography.headlineMedium, fontSize = 20.sp, color = TextPrimary)
                    if (profile.isVerified) Icon(Icons.Filled.Verified, "Верифициран", tint = ForestSage, modifier = Modifier.size(18.dp))
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.LocationOn, null, tint = TextMuted, modifier = Modifier.size(14.dp))
                    Text(listOfNotNull(profile.city, profile.neighborhood).joinToString(", "), fontSize = 13.sp, color = TextMuted)
                }
            }
        }
        if (!profile.bio.isNullOrBlank()) Text(profile.bio, fontSize = 13.sp, color = TextMuted)
        if (message != null) ErrorBox(message)

        ReCard(container = SageSoft) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Mascot(76.dp)
                Column(Modifier.weight(1f)) {
                    Text("Твоят спътник", fontSize = 11.sp, color = ForestSage, style = MaterialTheme.typography.labelSmall)
                    Text("Ниво ${profile.ecoLevel}: ${levelName(profile.ecoLevel)}", style = MaterialTheme.typography.titleMedium, color = TextPrimary)
                    Text("${profile.ecoPoints} точки", fontSize = 12.sp, color = TextMuted)
                }
            }
            Box(Modifier.padding(top = 10.dp).fillMaxWidth().height(10.dp).clip(CircleShape).background(CardSurface)) {
                Box(Modifier.fillMaxWidth(((profile.ecoPoints % 400) / 400f).coerceIn(0.03f, 1f)).height(10.dp).clip(CircleShape).background(ForestSage))
            }
        }

        SectionTitle("Еко-въздействие")
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Stat(Icons.Filled.Eco, "${fmt(profile.kgSaved)} кг", "избегнати отпадъци", Modifier.weight(1f))
            Stat(Icons.Filled.Air, "${fmt(profile.co2SavedKg)} кг", "CO₂ спестени", Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Stat(Icons.Filled.Savings, "${fmt(profile.eurSaved)} €", "спестени пари", Modifier.weight(1f))
            Stat(Icons.Filled.LocalFireDepartment, "${profile.streakDays} дни", "поредна серия", Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Stat(Icons.Filled.Eco, "${profile.scansCount}", "сканирани вещи", Modifier.weight(1f))
            Stat(Icons.Filled.Eco, "${profile.hubPostsCount}", "публикации в Хъба", Modifier.weight(1f))
        }

        if (!editing) {
            SectionTitle("Моите инструменти у дома")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                if (profile.tools.isEmpty()) Text("Още няма добавени инструменти.", fontSize = 13.sp, color = TextMuted)
                profile.tools.forEach { Tag(it, Tone.Sage) }
            }
            ReButton("Редактирай профила", onClick = { editing = true }, filled = false)
        } else {
            SectionTitle("Редакция на профила")
            ReField(name, { name = it.take(60) }, "Име")
            SectionTitle("Град")
            CityDropdown(city, { city = it })
            ReField(hood, { hood = it.take(80) }, "Квартал (напр. ж.к. Лозенец)")
            ReField(bio, { bio = it.take(280) }, "За мен", singleLine = false)
            SectionTitle("Инструменти у дома")
            ToolChips(tools) { t -> tools = if (t in tools) tools - t else tools + t }
            ReButton("Запази", onClick = {
                onSave(ProfileUpdate(displayName = name.trim(), city = city, neighborhood = hood.trim(), bio = bio.trim(), tools = tools))
                editing = false
            }, enabled = name.trim().length >= 2, loading = busy)
            ReButton("Отказ", onClick = { editing = false }, filled = false)
        }

        ReButton("Настройки и комфорт за очите", onClick = onSettings, filled = false)
        ReButton("Изход", onClick = onLogout, clay = true)
    }
}
