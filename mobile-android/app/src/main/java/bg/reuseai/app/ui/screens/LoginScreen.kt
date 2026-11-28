package bg.reuseai.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.ui.AuthScaffold
import bg.reuseai.app.ui.ErrorBox
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

@Composable
fun LoginScreen(busy: Boolean, error: String?, notice: String?, onLogin: (String, String) -> Unit, onGoRegister: () -> Unit) {
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }

    AuthScaffold {
        Column(Modifier.fillMaxWidth().padding(top = 24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Mascot(150.dp)
            Text("ReUse AI", style = MaterialTheme.typography.headlineMedium, color = TextPrimary)
            Text("Дай втори живот на вещите си.", fontSize = 14.sp, color = TextMuted, textAlign = TextAlign.Center)
        }
        if (error != null) ErrorBox(error)
        if (notice != null) Text(notice, fontSize = 14.sp, color = ForestSage)
        if (busy) LoadingState("Свързване със сървъра… (първия път може да отнеме до минута)")
        ReField(email, { email = it.take(254) }, "Имейл", keyboard = KeyboardOptions(keyboardType = KeyboardType.Email))
        ReField(password, { password = it.take(72) }, "Парола", password = true, keyboard = KeyboardOptions(keyboardType = KeyboardType.Password))
        ReButton("Вход", onClick = { onLogin(email, password) }, enabled = email.isNotBlank() && password.isNotEmpty(), loading = busy)
        Text(
            "Нямаш профил? Регистрирай се",
            color = ForestSage, fontWeight = FontWeight.SemiBold, fontSize = 14.sp, textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().clickable(onClick = onGoRegister).padding(12.dp),
        )
    }
}
