package bg.reuseai.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.Policies
import bg.reuseai.app.data.SUPPORT_EMAIL
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReCard
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.ReSwitch
import bg.reuseai.app.ui.SectionTitle
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

/** Състояние и действия за имейл предпочитания и изтриване — идват от AppViewModel. */
data class AccountActions(
    val optIn: Boolean,
    val busy: Boolean,
    val message: String?,
    val deleteError: String?,
    val codeSent: Boolean,
    val onOptIn: (Boolean) -> Unit,
    val onSendDeleteCode: () -> Unit,
    val onDelete: (password: String?, code: String?) -> Unit,
    val onDismissDelete: () -> Unit,
)

/** Долен лист с една политика; текстът е от website/src/content/policies.json. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PolicySheet(documentId: String, onDismiss: () -> Unit) {
    val context = LocalContext.current
    val policies = remember { Policies.load(context) }
    val document = policies?.document(documentId)
    ModalBottomSheet(onDismissRequest = onDismiss, containerColor = CardSurface) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (document == null) {
                ErrorBox("Текстът не можа да се зареди. Пиши ни на $SUPPORT_EMAIL.")
            } else {
                Text(document.title, style = MaterialTheme.typography.headlineMedium, fontSize = 22.sp, color = TextPrimary)
                Text(document.summary, fontSize = 14.sp, color = ForestSage, fontWeight = FontWeight.SemiBold)
                Text("Последна промяна: ${policies.updated}", fontSize = 12.sp, color = TextMuted)
                document.sections.forEach { section ->
                    Text(section.heading, style = MaterialTheme.typography.titleMedium, color = TextPrimary, modifier = Modifier.padding(top = 8.dp))
                    section.body.forEach { Text(it, fontSize = 14.sp, color = TextPrimary) }
                }
                Text("Поддръжка: $SUPPORT_EMAIL", fontSize = 13.sp, color = TextMuted, modifier = Modifier.padding(vertical = 12.dp))
            }
            ReButton("Затвори", onClick = onDismiss, filled = false)
        }
    }
}

private val POLICY_LINKS = listOf(
    "privacy" to "Политика за поверителност",
    "terms" to "Условия за ползване",
    "refund" to "Възстановяване · 100% Безплатно · Без скрити такси",
    "cookies" to "Политика за бисквитки",
    "delete_data" to "Изтриване на данни",
)

@Composable
fun AccountDataSection(actions: AccountActions) {
    var policy by remember { mutableStateOf<String?>(null) }
    var confirming by remember { mutableStateOf(false) }

    ReCard {
        SectionTitle("Имейл предпочитания")
        Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Информационни имейли", fontSize = 14.sp, style = MaterialTheme.typography.titleMedium, color = TextPrimary)
                Text(
                    if (actions.optIn) "Включени — изключи, за да се отпишеш." else "Изключени. Кодовете за вход идват винаги.",
                    fontSize = 12.sp, color = TextMuted,
                )
            }
            ReSwitch(actions.optIn) { if (!actions.busy) actions.onOptIn(it) }
        }
        if (actions.message != null) Text(actions.message, fontSize = 12.sp, color = ForestSage)
    }

    ReCard {
        SectionTitle("Политики и поддръжка")
        POLICY_LINKS.forEach { (id, label) ->
            Row(Modifier.fillMaxWidth().clickable { policy = id }.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(label, fontSize = 14.sp, color = TextPrimary, modifier = Modifier.weight(1f))
                Icon(Icons.Filled.ChevronRight, null, tint = TextMuted)
            }
        }
        Text("Поддръжка: $SUPPORT_EMAIL", fontSize = 12.sp, color = TextMuted)
    }

    ReButton("Изтрий профила и всички мои данни", onClick = { confirming = true }, clay = true)

    policy?.let { PolicySheet(it) { policy = null } }

    if (confirming) {
        var password by remember { mutableStateOf("") }
        var code by remember { mutableStateOf("") }
        val useCode = actions.codeSent
        val ready = if (useCode) code.length == 6 else password.isNotEmpty()
        val close = {
            confirming = false
            actions.onDismissDelete()
        }
        AlertDialog(
            onDismissRequest = { if (!actions.busy) close() },
            title = { Text("Изтриване на профила") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Ще изтрием завинаги профила, сканиранията, снимките, публикациите и коментарите ти. Това не може да се върне.", fontSize = 13.sp)
                    if (useCode) {
                        Text("Въведи кода, изпратен от $SUPPORT_EMAIL.", fontSize = 13.sp, color = TextMuted)
                        ReField(code, { typed -> code = typed.filter { it in '0'..'9' }.take(6) }, "6-цифрен код",
                            keyboard = KeyboardOptions(keyboardType = KeyboardType.NumberPassword))
                    } else {
                        ReField(password, { password = it.take(72) }, "Паролата ти", password = true,
                            keyboard = KeyboardOptions(keyboardType = KeyboardType.Password))
                        TextButton(onClick = actions.onSendDeleteCode, enabled = !actions.busy) { Text("Вместо парола: изпрати ми код") }
                    }
                    if (actions.deleteError != null) ErrorBox(actions.deleteError)
                    if (actions.busy) LoadingState("Момент…")
                }
            },
            confirmButton = {
                TextButton(
                    enabled = ready && !actions.busy,
                    onClick = { if (useCode) actions.onDelete(null, code) else actions.onDelete(password, null) },
                ) { Text("Изтрий завинаги") }
            },
            dismissButton = { TextButton(onClick = close, enabled = !actions.busy) { Text("Отказ") } },
        )
    }
}
