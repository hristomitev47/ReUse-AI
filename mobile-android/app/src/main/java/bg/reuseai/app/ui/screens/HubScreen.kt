package bg.reuseai.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ChatBubbleOutline
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.FavoriteBorder
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Send
import androidx.compose.material3.CircularProgressIndicator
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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import bg.reuseai.app.data.CATEGORY_LABELS
import bg.reuseai.app.data.CommentDto
import bg.reuseai.app.data.PostDto
import bg.reuseai.app.ui.EmptyState
import bg.reuseai.app.ui.ErrorState
import bg.reuseai.app.ui.LoadingState
import bg.reuseai.app.ui.ReButton
import bg.reuseai.app.ui.ItemPhoto
import bg.reuseai.app.ui.Pill
import bg.reuseai.app.ui.ReCard
import bg.reuseai.app.ui.ReField
import bg.reuseai.app.ui.ScreenScaffold
import bg.reuseai.app.ui.Tag
import bg.reuseai.app.ui.Tone
import bg.reuseai.app.ui.theme.CardSurface
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.Linen
import bg.reuseai.app.ui.theme.Terracotta
import bg.reuseai.app.ui.theme.TerracottaSoft
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary

@Composable
fun HubScreen(
    posts: List<PostDto>,
    loading: Boolean,
    error: String?,
    category: String?,
    onCategory: (String?) -> Unit,
    onLike: (PostDto) -> Unit,
    expandedId: String?,
    comments: List<CommentDto>,
    commentsLoading: Boolean,
    onToggleComments: (PostDto) -> Unit,
    onSendComment: (String, String, () -> Unit) -> Unit,
    hasNext: Boolean,
    onReload: () -> Unit,
    onLoadMore: () -> Unit,
    likingIds: Set<String>,
    commentSending: Boolean,
    commentsError: String?,
    onReloadComments: (String) -> Unit,
    hasOlderComments: Boolean,
    onOlderComments: (String) -> Unit,
    query: String,
    onSearch: (String) -> Unit,
) {
    ScreenScaffold {
        Text("Еко Хъб", style = MaterialTheme.typography.headlineMedium, color = TextPrimary)
        Text("Идеи от AI, споделени от хора като теб.", fontSize = 13.sp, color = TextMuted)

        var typed by remember(query) { mutableStateOf(query) }
        ReField(
            typed, { typed = it.take(60) }, "Търси в идеите",
            keyboard = KeyboardOptions(imeAction = ImeAction.Search),
            actions = KeyboardActions(onSearch = { onSearch(typed) }),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            ReButton("Търси", onClick = { onSearch(typed) }, filled = false, modifier = Modifier.weight(1f))
            if (query.isNotEmpty()) ReButton("Изчисти", onClick = { typed = ""; onSearch("") }, filled = false, modifier = Modifier.weight(1f))
        }

        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Pill("Всички", active = category == null, onClick = { onCategory(null) })
            CATEGORY_LABELS.forEach { (key, label) -> Pill(label, active = category == key, onClick = { onCategory(key) }) }
        }

        if (error != null) ErrorState(error, onReload)
        if (loading && posts.isEmpty()) LoadingState("Зареждам идеите в Хъба…")
        if (!loading && posts.isEmpty() && error == null) {
            EmptyState("Още няма публикации тук", "Снимай вещ, избери AI идея и я сподели — Майстор Ежко чака!")
        }

        posts.forEach { p ->
            ReCard {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(
                        p.authorName.take(1).uppercase(), color = CardSurface, fontSize = 13.sp,
                        modifier = Modifier.clip(CircleShape).background(ForestSage).padding(horizontal = 11.dp, vertical = 7.dp),
                    )
                    Column(Modifier.weight(1f)) {
                        Text(p.authorName, fontSize = 13.sp, style = MaterialTheme.typography.titleMedium)
                        if (!p.authorCity.isNullOrBlank()) Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Filled.LocationOn, null, tint = TextMuted, modifier = Modifier.size(12.dp))
                            Text(p.authorCity, fontSize = 11.sp, color = TextMuted)
                        }
                    }
                    if (p.status == "pending") Tag("Чака одобрение", Tone.Amber)
                    else if (p.status == "featured") Tag("Избор на Ежко", Tone.Clay)
                    else Tag(CATEGORY_LABELS[p.category] ?: "Други", Tone.Neutral)
                }
                ItemPhoto(p.photoUrl, Icons.Filled.Image, 140.dp, modifier = Modifier.padding(top = 10.dp).fillMaxWidth().size(width = 400.dp, height = 140.dp))
                if (!p.caption.isNullOrBlank()) Text(p.caption, fontSize = 13.sp, color = TextPrimary, modifier = Modifier.padding(top = 10.dp))
                Column(
                    Modifier.padding(top = 10.dp).fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(TerracottaSoft).padding(10.dp),
                ) {
                    Text("AI идея", fontSize = 11.sp, color = Terracotta, style = MaterialTheme.typography.labelSmall)
                    Text(p.idea.title, fontSize = 14.sp, style = MaterialTheme.typography.titleMedium, color = TextPrimary)
                    if (!p.idea.description.isNullOrBlank()) Text(p.idea.description, fontSize = 12.sp, color = TextMuted)
                }
                Row(Modifier.padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(18.dp), verticalAlignment = Alignment.CenterVertically) {
                    Row(Modifier.clickable(enabled = p.id !in likingIds) { onLike(p) }.padding(4.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        Icon(if (p.likedByMe) Icons.Filled.Favorite else Icons.Filled.FavoriteBorder, null, tint = Terracotta, modifier = Modifier.size(20.dp))
                        Text("${p.likesCount}", fontSize = 13.sp, color = TextPrimary)
                    }
                    Row(Modifier.clickable { onToggleComments(p) }.padding(4.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        Icon(Icons.Filled.ChatBubbleOutline, null, tint = if (expandedId == p.id) ForestSage else TextMuted, modifier = Modifier.size(20.dp))
                        Text("${p.commentsCount}", fontSize = 13.sp, color = TextPrimary)
                    }
                }
                if (expandedId == p.id) {
                    Column(Modifier.padding(top = 10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (commentsLoading) LoadingState("Зареждам коментарите…")
                        if (commentsError != null) ErrorState(commentsError, { onReloadComments(p.id) })
                        if (!commentsLoading && commentsError == null && comments.isEmpty()) {
                            Text("Още няма коментари. Бъди първият!", fontSize = 12.sp, color = TextMuted)
                        }
                        if (hasOlderComments && !commentsLoading) {
                            ReButton("Покажи по-стари коментари", onClick = { onOlderComments(p.id) }, filled = false)
                        }
                        comments.forEach { c ->
                            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(Linen).padding(10.dp)) {
                                Text(c.authorName, fontSize = 12.sp, fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold, color = TextPrimary)
                                Text(c.body, fontSize = 13.sp, color = TextPrimary)
                            }
                        }
                        var text by remember(p.id) { mutableStateOf("") }
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            ReField(text, { text = it.take(500) }, "Напиши коментар", modifier = Modifier.weight(1f))
                            val canSend = text.isNotBlank() && !commentSending
                            if (commentSending) {
                                CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 2.dp, color = ForestSage)
                            } else {
                                Icon(
                                    Icons.Filled.Send, "Изпрати", tint = if (canSend) ForestSage else TextMuted,
                                    modifier = Modifier.size(28.dp).clickable(enabled = canSend) { onSendComment(p.id, text) { text = "" } },
                                )
                            }
                        }
                    }
                }
            }
        }
        if (hasNext) ReButton("Покажи още идеи", onClick = onLoadMore, filled = false, loading = loading)
    }
}
