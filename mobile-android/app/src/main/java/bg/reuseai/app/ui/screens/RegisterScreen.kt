package bg.reuseai.app.ui.screens

import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.CITIES
import bg.reuseai.app.data.TOOL_OPTIONS
import bg.reuseai.app.ui.AuthScaffold
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.Pill
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.SectionTitle
import bg.reuseai.app.ui.theme.Border
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

private const val NO_CITY = "Не посочвам град"

/** Падащо меню за град — споделено с профила. */
@Composable
fun CityDropdown(city: String, onSelect: (String) -> Unit, modifier: Modifier = Modifier) {
    var open by remember { mutableStateOf(false) }
    Box(modifier.fillMaxWidth()) {
        Row(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).border(1.dp, Border, RoundedCornerShape(14.dp))
                .clickable { open = true }.padding(horizontal = 14.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(city.ifEmpty { NO_CITY }, fontSize = 15.sp, color = TextPrimary, modifier = Modifier.weight(1f))
            Icon(Icons.Filled.KeyboardArrowDown, null, tint = TextMuted)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }, containerColor = CardSurface) {
            (listOf("") + CITIES).forEach { c ->
                DropdownMenuItem(text = { Text(c.ifEmpty { NO_CITY }, color = TextPrimary) }, onClick = { onSelect(c); open = false })
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ToolChips(selected: List<String>, onToggle: (String) -> Unit) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        (TOOL_OPTIONS + selected.filter { it !in TOOL_OPTIONS }).forEach { t -> Pill(t, active = t in selected, onClick = { onToggle(t) }) }
    }
}

@Composable
fun RegisterScreen(busy: Boolean, error: String?, onRegister: (String, String, String, String, List<String>, Boolean) -> Unit, onBack: () -> Unit) {
    var name by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var city by remember { mutableStateOf("") }
    var news by remember { mutableStateOf(false) }
    var policy by remember { mutableStateOf<String?>(null) }
    var tools by remember { mutableStateOf(listOf<String>()) }
    val valid = name.trim().length >= 2 && email.contains("@") && password.length >= 8

    AuthScaffold {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Mascot(72.dp)
            Text("Създай профил", style = MaterialTheme.typography.headlineMedium, color = TextPrimary, modifier = Modifier.padding(start = 8.dp))
        }
        if (error != null) ErrorBox(error)
        if (busy) LoadingState("Свързване със сървъра… Създавам профила ти.")
        ReField(name, { name = it.take(52) }, "Име")
        ReField(email, { email = it.take(254) }, "Имейл", keyboard = KeyboardOptions(keyboardType = KeyboardType.Email))
        ReField(password, { password = it.take(72) }, "Парола (поне 8 знака, буква и цифра)", password = true, keyboard = KeyboardOptions(keyboardType = KeyboardType.Password))
        SectionTitle("Град (по желание)")
        CityDropdown(city, { city = it })
        SectionTitle("Инструменти у дома (по желание)")
        ToolChips(tools) { t -> tools = if (t in tools) tools - t else tools + t }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = news, onCheckedChange = { news = it })
            Text("Искам информационни имейли (по желание, може да се спрат)", fontSize = 13.sp, color = TextPrimary)
        }
        Text("С регистрацията приемаш Условията и Политиката за поверителност. Ще изпратим код на имейла ти.", fontSize = 12.sp, color = TextMuted)
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Text("Условия", color = ForestSage, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.clickable { policy = "terms" }.padding(vertical = 4.dp))
            Text("Поверителност", color = ForestSage, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.clickable { policy = "privacy" }.padding(vertical = 4.dp))
        }
        ReButton("Регистрация", onClick = { onRegister(name, email, password, city, tools, news) }, enabled = valid, loading = busy)
        policy?.let { PolicySheet(it) { policy = null } }
        Text(
            "Вече имаш профил? Вход", color = ForestSage, fontWeight = FontWeight.SemiBold, fontSize = 14.sp, textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().clickable(onClick = onBack).padding(12.dp),
        )
    }
}
