package bg.reuseai.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.ProfileDto
import bg.reuseai.app.data.ProfileUpdate
import bg.reuseai.app.data.SettingsDto
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.ErrorState
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReCard
import bg.reuseai.app.ui.ReSwitch
import bg.reuseai.app.ui.ScreenScaffold
import bg.reuseai.app.ui.SectionTitle
import bg.reuseai.app.ui.theme.Border
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.DarkPalette
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.LightPalette
import bg.reuseai.app.ui.theme.Palette
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

@Composable
private fun ThemeCard(name: String, hint: String, selected: Boolean, p: Palette, onClick: () -> Unit, modifier: Modifier) {
    val shape = RoundedCornerShape(18.dp)
    Column(
        modifier.clip(shape).background(CardSurface).border(BorderStroke(if (selected) 2.dp else 1.dp, if (selected) ForestSage else Border), shape)
            .clickable(onClick = onClick).padding(10.dp),
    ) {
        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(p.linen).padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Box(Modifier.width(40.dp).height(6.dp).clip(RoundedCornerShape(50)).background(p.text.copy(alpha = 0.7f)))
            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).background(p.card).padding(8.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Box(Modifier.width(56.dp).height(6.dp).clip(RoundedCornerShape(50)).background(p.text.copy(alpha = 0.8f)))
                Box(Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(50)).background(p.text.copy(alpha = 0.25f)))
                Box(Modifier.width(40.dp).height(14.dp).clip(RoundedCornerShape(6.dp)).background(p.sage))
            }
        }
        Text(name, fontSize = 14.sp, style = MaterialTheme.typography.titleMedium, color = TextPrimary, modifier = Modifier.padding(top = 8.dp))
        Text(hint, fontSize = 11.sp, color = TextMuted)
    }
}

@Composable
private fun SwitchRow(title: String, desc: String, on: Boolean, onChange: (Boolean) -> Unit) {
    // Докато настройките не са заредени, AppViewModel.updateSettings не изпраща нищо.
    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(title, fontSize = 14.sp, style = MaterialTheme.typography.titleMedium, color = TextPrimary)
            Text(desc, fontSize = 12.sp, color = TextMuted)
        }
        ReSwitch(on, onChange)
    }
}

@Composable
fun SettingsScreen(
    profile: ProfileDto,
    settings: SettingsDto,
    onSettings: (SettingsDto) -> Unit,
    onCity: (ProfileUpdate) -> Unit,
    onBack: () -> Unit,
    loaded: Boolean,
    busy: Boolean,
    error: String?,
    onReload: () -> Unit,
    cityBusy: Boolean,
    cityMessage: String?,
    account: AccountActions,
) {
    ScreenScaffold {
        Text("Настройки", style = MaterialTheme.typography.headlineMedium, color = TextPrimary)
        Text("Комфорт за очите", fontSize = 13.sp, color = TextMuted)

        if (error != null) ErrorState(error, onReload)
        if (!loaded && error == null) LoadingState("Зареждам настройките…")
        if (busy) LoadingState("Записвам…")
        if (cityBusy) LoadingState("Записвам града…")
        if (cityMessage != null) ErrorBox(cityMessage)

        SectionTitle("Тема")
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ThemeCard("Дневен лен", "Warm Linen", settings.theme == "warm_linen", LightPalette, { onSettings(settings.copy(theme = "warm_linen")) }, Modifier.weight(1f))
            ThemeCard("Нощен мъх", "Dark Moss", settings.theme == "dark_moss", DarkPalette, { onSettings(settings.copy(theme = "dark_moss")) }, Modifier.weight(1f))
        }
        ReCard {
            SwitchRow("Автоматична тъмна тема вечер", "След 20:00 приложението става „Нощен мъх“", settings.autoDarkInEvening) { onSettings(settings.copy(autoDarkInEvening = it)) }
        }

        SectionTitle("Град")
        CityDropdown(profile.city, { onCity(ProfileUpdate(city = it)) })

        ReCard {
            SectionTitle("Известия")
            Text("Изборът се записва; самите известия в приложението още не са направени.", fontSize = 12.sp, color = TextMuted)
            SwitchRow("Активност в Хъба", "Харесвания и коментари под твоите идеи", settings.notifyHubActivity) { onSettings(settings.copy(notifyHubActivity = it)) }
            SwitchRow("Нови идеи от AI", "Предложения според инструментите ти", settings.notifyNewIdeas) { onSettings(settings.copy(notifyNewIdeas = it)) }
        }
        ReCard {
            SectionTitle("Поверителност")
            SwitchRow("Публичен профил", "Другите виждат името и значките ти", settings.profilePublic) { onSettings(settings.copy(profilePublic = it)) }
            SwitchRow("Показвай града ми", "В публикациите ти в Хъба", settings.showCityInPosts) { onSettings(settings.copy(showCityInPosts = it)) }
        }
        AccountDataSection(account)
        ReButton("Назад към профила", onClick = onBack, filled = false)
    }
}
