package bg.reuseai.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.SUPPORT_EMAIL
import bg.reuseai.app.data.secondsLeft
import bg.reuseai.app.ui.AuthScaffold
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary
import kotlinx.coroutines.delay

@Composable
fun VerifyCodeScreen(
    email: String,
    isRegistration: Boolean,
    resendAvailableAt: Long,
    busy: Boolean,
    error: String?,
    notice: String?,
    onVerify: (String) -> Unit,
    onResend: () -> Unit,
    onBack: () -> Unit,
) {
    var code by rememberSaveable { mutableStateOf("") }
    var left by remember { mutableStateOf(secondsLeft(resendAvailableAt, System.currentTimeMillis())) }
    LaunchedEffect(resendAvailableAt) {
        do {
            left = secondsLeft(resendAvailableAt, System.currentTimeMillis())
            delay(500)
        } while (left > 0)
    }

    AuthScaffold {
        Column(Modifier.fillMaxWidth().padding(top = 24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Mascot(120.dp)
            Text(if (isRegistration) "Потвърди профила си" else "Потвърди входа", style = MaterialTheme.typography.headlineMedium, color = TextPrimary)
            Text(
                "Изпратихме 6-цифрен код от $SUPPORT_EMAIL до $email. Кодът важи 10 минути. Провери и папка „Спам“.",
                fontSize = 14.sp, color = TextMuted, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 8.dp),
            )
        }
        if (error != null) ErrorBox(error)
        if (notice != null) Text(notice, fontSize = 13.sp, color = ForestSage)
        if (busy) LoadingState("Проверявам кода…")
        ReField(
            code, { typed -> code = typed.filter { it in '0'..'9' }.take(6) }, "6-цифрен код",
            keyboard = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
        )
        ReButton("Потвърди", onClick = { onVerify(code) }, enabled = code.length == 6, loading = busy)
        ReButton(
            if (left > 0) "Изпрати пак след $left сек." else "Изпрати кода пак",
            onClick = onResend, filled = false, enabled = left == 0 && !busy,
        )
        Text(
            "Назад", color = ForestSage, fontWeight = FontWeight.SemiBold, fontSize = 14.sp, textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().clickable(onClick = onBack).padding(12.dp),
        )
    }
}
