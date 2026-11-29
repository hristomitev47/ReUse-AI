package bg.reuseai.app.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Groups
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Lightbulb
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.R
import bg.reuseai.app.data.Net
import bg.reuseai.app.ui.theme.AmberSoft
import bg.reuseai.app.ui.theme.AmberText
import bg.reuseai.app.ui.theme.Border
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.LightPalette
import bg.reuseai.app.ui.theme.Linen
import bg.reuseai.app.ui.theme.LocalPalette
import bg.reuseai.app.ui.theme.SageSoft
import bg.reuseai.app.ui.theme.Secondary
import bg.reuseai.app.ui.theme.Terracotta
import bg.reuseai.app.ui.theme.TerracottaSoft
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary
import coil.compose.AsyncImage

enum class Tab(val label: String, val icon: ImageVector) {
    Home("Начало", Icons.Filled.Home),
    Ideas("Идеи", Icons.Filled.Lightbulb),
    Scan("Снимай", Icons.Filled.CameraAlt),
    Hub("Хъб", Icons.Filled.Groups),
    Profile("Профил", Icons.Filled.Person),
}

/** Рамка на екран: превъртащо съдържание над общата долна лента. */
@Composable
fun ScreenScaffold(content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
        content = content,
    )
}

/** Екран без долна лента (вход/регистрация): центриран, превъртащ се. */
@Composable
fun AuthScaffold(content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Linen)
            .statusBarsPadding()
            .navigationBarsPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
        content = content,
    )
}

@Composable
fun AppBottomBar(active: Tab, onSelect: (Tab) -> Unit) {
    val divider = Border
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(CardSurface)
            // drawBehind: линията остава под бутона „Снимай“, а не върху него.
            .drawBehind {
                val stroke = 1.dp.toPx()
                drawLine(divider, Offset(0f, stroke / 2), Offset(size.width, stroke / 2), stroke)
            }
            .navigationBarsPadding()
            .padding(horizontal = 6.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.SpaceAround,
        verticalAlignment = Alignment.Bottom,
    ) {
        Tab.entries.forEach { tab ->
            if (tab == Tab.Scan) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.width(64.dp).clickable { onSelect(tab) },
                ) {
                    Box(
                        modifier = Modifier
                            .offset(y = (-18).dp)
                            .shadow(6.dp, CircleShape)
                            .size(56.dp)
                            .clip(CircleShape)
                            .background(ForestSage)
                            .border(4.dp, CardSurface, CircleShape),
                        contentAlignment = Alignment.Center,
                    ) { Icon(tab.icon, null, tint = CardSurface, modifier = Modifier.size(26.dp)) }
                    Text(tab.label, fontSize = 10.sp, fontWeight = FontWeight.SemiBold, color = ForestSage, modifier = Modifier.offset(y = (-14).dp))
                }
            } else {
                val tint = if (tab == active) ForestSage else TextMuted
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.width(64.dp).clip(RoundedCornerShape(12.dp)).clickable { onSelect(tab) }.padding(vertical = 4.dp),
                ) {
                    Icon(tab.icon, null, tint = tint, modifier = Modifier.size(22.dp))
                    Text(tab.label, fontSize = 10.sp, fontWeight = FontWeight.Medium, color = tint)
                }
            }
        }
    }
}

@Composable
fun ReCard(
    modifier: Modifier = Modifier,
    container: Color = CardSurface,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(20.dp)
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(container)
            .border(1.dp, Border, shape)
            .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier)
            .padding(16.dp),
        content = content,
    )
}

@Composable
fun Pill(text: String, active: Boolean = false, onClick: () -> Unit = {}, modifier: Modifier = Modifier) {
    Text(
        text = text,
        fontSize = 13.sp,
        fontWeight = FontWeight.Medium,
        color = if (active) CardSurface else TextMuted,
        modifier = modifier
            .clip(CircleShape)
            .background(if (active) ForestSage else CardSurface)
            .border(1.dp, if (active) ForestSage else Border, CircleShape)
            .clickable(onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 7.dp),
    )
}

enum class Tone { Sage, Clay, Neutral, Amber }

@Composable
fun Tag(text: String, tone: Tone = Tone.Sage) {
    val (bg, fg) = when (tone) {
        Tone.Sage -> SageSoft to ForestSage
        Tone.Clay -> TerracottaSoft to Terracotta
        Tone.Neutral -> Secondary to TextMuted
        Tone.Amber -> AmberSoft to AmberText
    }
    Text(
        text = text,
        fontSize = 11.sp,
        fontWeight = FontWeight.Medium,
        color = fg,
        modifier = Modifier.clip(CircleShape).background(bg).padding(horizontal = 10.dp, vertical = 4.dp),
    )
}

@Composable
fun ReButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    clay: Boolean = false,
    filled: Boolean = true,
    enabled: Boolean = true,
    loading: Boolean = false,
) {
    Button(
        onClick = onClick,
        enabled = enabled && !loading,
        modifier = modifier.fillMaxWidth().height(50.dp),
        shape = RoundedCornerShape(14.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = if (!filled) Secondary else if (clay) Terracotta else ForestSage,
            contentColor = if (filled) CardSurface else TextPrimary,
            disabledContainerColor = Border,
            disabledContentColor = TextMuted,
        ),
        contentPadding = PaddingValues(horizontal = 16.dp),
    ) {
        if (loading) CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp, color = CardSurface)
        else Text(text, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
    }
}

@Composable
fun ReField(
    value: String,
    onChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    password: Boolean = false,
    keyboard: KeyboardOptions = KeyboardOptions.Default,
    singleLine: Boolean = true,
    actions: KeyboardActions = KeyboardActions.Default,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        label = { Text(label) },
        singleLine = singleLine,
        visualTransformation = if (password) PasswordVisualTransformation() else VisualTransformation.None,
        keyboardOptions = keyboard,
        keyboardActions = actions,
        shape = RoundedCornerShape(14.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = ForestSage, unfocusedBorderColor = Border,
            focusedLabelColor = ForestSage, unfocusedLabelColor = TextMuted,
            focusedTextColor = TextPrimary, unfocusedTextColor = TextPrimary,
            focusedContainerColor = CardSurface, unfocusedContainerColor = CardSurface, cursorColor = ForestSage,
        ),
        modifier = modifier.fillMaxWidth(),
    )
}

@Composable
fun ReSwitch(checked: Boolean, onChange: (Boolean) -> Unit) {
    Switch(
        checked = checked,
        onCheckedChange = onChange,
        colors = SwitchDefaults.colors(
            checkedTrackColor = ForestSage, checkedThumbColor = CardSurface,
            uncheckedTrackColor = Border, uncheckedThumbColor = CardSurface, uncheckedBorderColor = Border,
        ),
    )
}

@Composable
fun SectionTitle(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, color = TextPrimary)
}

/** Зареждане с кратко обяснение. */
@Composable
fun LoadingState(text: String = "Зареждане…", modifier: Modifier = Modifier) {
    Row(
        modifier.fillMaxWidth().padding(12.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp, color = ForestSage)
        Text(text, fontSize = 13.sp, color = TextMuted)
    }
}

/** Празен списък: Майстор Ежко и какво да направиш. */
@Composable
fun EmptyState(title: String, hint: String, modifier: Modifier = Modifier) {
    Column(
        modifier.fillMaxWidth().padding(vertical = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Mascot(96.dp)
        Text(title, style = MaterialTheme.typography.titleMedium, color = TextPrimary, textAlign = TextAlign.Center)
        Text(hint, fontSize = 13.sp, color = TextMuted, textAlign = TextAlign.Center)
    }
}

/** Грешка с бутон за повторен опит. */
@Composable
fun ErrorState(message: String, onRetry: () -> Unit, modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        ErrorBox(message)
        ReButton("Опитай пак", onClick = onRetry, filled = false)
    }
}

@Composable
fun ErrorBox(message: String, modifier: Modifier = Modifier) {
    Row(
        modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(AmberSoft).padding(12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(Icons.Filled.Warning, null, tint = AmberText, modifier = Modifier.size(18.dp))
        Text(message, fontSize = 13.sp, color = AmberText)
    }
}

/** Майстор Ежко. Multiply: бялото на PNG-то се слива със светлия фон; в тъмна тема стои върху светла подложка. */
@Composable
fun Mascot(size: Dp, modifier: Modifier = Modifier) {
    val dark = LocalPalette.current.dark
    val image: @Composable (Modifier) -> Unit = { m ->
        Image(
            painter = painterResource(R.drawable.mascot),
            contentDescription = "Майстор Ежко",
            contentScale = ContentScale.Fit,
            modifier = m
                .drawWithContent {
                    drawIntoCanvas { canvas ->
                        val paint = Paint().apply { blendMode = BlendMode.Multiply }
                        canvas.saveLayer(Rect(0f, 0f, this.size.width, this.size.height), paint)
                        drawContent()
                        canvas.restore()
                    }
                },
        )
    }
    if (dark) {
        Box(modifier.size(size).clip(RoundedCornerShape(size / 4)).background(LightPalette.linen)) { image(Modifier.size(size)) }
    } else {
        image(modifier.size(size))
    }
}

/** Снимка от сървъра (Coil) или цветен заместител, когато няма снимка. */
@Composable
fun ItemPhoto(path: String?, icon: ImageVector, size: Dp, modifier: Modifier = Modifier, clay: Boolean = false) {
    val url = Net.absoluteUrl(path)
    if (url != null) {
        AsyncImage(
            model = url, contentDescription = null, contentScale = ContentScale.Crop,
            modifier = modifier.size(size).clip(RoundedCornerShape(14.dp)),
        )
    } else {
        Box(
            modifier = modifier.size(size).clip(RoundedCornerShape(14.dp)).background(if (clay) TerracottaSoft else SageSoft),
            contentAlignment = Alignment.Center,
        ) { Icon(icon, null, tint = if (clay) Terracotta else ForestSage, modifier = Modifier.size(size / 2)) }
    }
}
