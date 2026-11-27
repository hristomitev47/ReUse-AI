package bg.reuseai.app

import android.Manifest
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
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
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import bg.reuseai.app.ui.AppBottomBar
import bg.reuseai.app.ui.Mascot
import bg.reuseai.app.ui.Tab
import bg.reuseai.app.ui.screens.HomePhotoScreen
import bg.reuseai.app.ui.screens.HubScreen
import bg.reuseai.app.ui.screens.IdeasScreen
import bg.reuseai.app.ui.screens.LoginScreen
import bg.reuseai.app.ui.screens.ProfileScreen
import bg.reuseai.app.ui.screens.RegisterScreen
import bg.reuseai.app.ui.screens.SettingsScreen
import bg.reuseai.app.ui.theme.ForestSage
import bg.reuseai.app.ui.theme.Linen
import bg.reuseai.app.ui.theme.ReUseTheme
import bg.reuseai.app.ui.theme.TextMuted
import bg.reuseai.app.ui.theme.TextPrimary
import java.io.File

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { ReUseTheme(dark = vm.darkTheme) { Root(vm) } }
    }
}

@Composable
private fun Root(vm: AppViewModel) {
    val profile = vm.profile
    when {
        vm.booting -> Box(Modifier.fillMaxSize().background(Linen), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Mascot(120.dp)
                CircularProgressIndicator(color = ForestSage)
            }
        }
        profile == null -> when (vm.authScreen) {
            AuthScreen.Login -> LoginScreen(
                busy = vm.authBusy, error = vm.authError, onLogin = vm::login,
                onGoRegister = { vm.authError = null; vm.authScreen = AuthScreen.Register },
            )
            AuthScreen.Register -> RegisterScreen(
                busy = vm.authBusy, error = vm.authError, onRegister = vm::register,
                onBack = { vm.authError = null; vm.authScreen = AuthScreen.Login },
            )
        }
        else -> MainShell(vm, profile)
    }
}

@Composable
private fun MainShell(vm: AppViewModel, profile: bg.reuseai.app.data.ProfileDto) {
    val context = LocalContext.current
    var chooser by remember { mutableStateOf(false) }
    var cameraUri by remember { mutableStateOf<Uri?>(null) }

    val takePicture = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val uri = cameraUri
        if (ok && uri != null) vm.analyze(uri)
    }
    val pickImage = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) vm.analyze(uri)
    }

    fun launchCamera() {
        val dir = File(context.cacheDir, "images").apply { mkdirs() }
        val file = File.createTempFile("scan_", ".jpg", dir)
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        cameraUri = uri
        takePicture.launch(uri)
    }
    val cameraPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) launchCamera() else vm.scanError = bg.reuseai.app.data.ApiException(-1, "Без достъп до камерата можеш да избереш снимка от галерията.")
    }

    BackHandler(enabled = vm.route == Route.Settings) { vm.route = Route.Profile }
    BackHandler(enabled = vm.route != Route.Home && vm.route != Route.Settings) { vm.route = Route.Home }

    val activeTab = when (vm.route) {
        Route.Home -> Tab.Home
        Route.Ideas -> Tab.Ideas
        Route.Hub -> Tab.Hub
        Route.Profile, Route.Settings -> Tab.Profile
    }

    Column(Modifier.fillMaxSize().background(Linen).statusBarsPadding()) {
        Box(Modifier.weight(1f)) {
            when (vm.route) {
                Route.Home -> HomePhotoScreen(
                    profile = profile, scans = vm.scans, analyzing = vm.analyzing, scanError = vm.scanError,
                    onScan = { chooser = true }, onOpenScan = vm::openScan,
                )
                Route.Ideas -> IdeasScreen(
                    scan = vm.currentScan, userTools = profile.tools, selectedIdeaId = vm.selectedIdeaId,
                    onSelectIdea = { vm.selectedIdeaId = it }, shareBusy = vm.shareBusy, shareMessage = vm.shareMessage,
                    onShare = vm::sharePost, onScan = { chooser = true },
                )
                Route.Hub -> HubScreen(
                    posts = vm.posts, loading = vm.hubLoading, error = vm.hubError, category = vm.hubCategory,
                    onCategory = vm::selectHubCategory, onLike = vm::toggleLike, expandedId = vm.expandedPostId,
                    comments = vm.comments, commentsLoading = vm.commentsLoading, onToggleComments = vm::toggleComments,
                    onSendComment = vm::sendComment,
                )
                Route.Profile -> ProfileScreen(
                    profile = profile, busy = vm.profileBusy, message = vm.profileMessage, onSave = vm::saveProfile,
                    onSettings = { vm.route = Route.Settings }, onLogout = vm::logout,
                )
                Route.Settings -> SettingsScreen(
                    profile = profile, settings = vm.settings, onSettings = vm::updateSettings, onCity = vm::saveProfile,
                    onBack = { vm.route = Route.Profile },
                )
            }
            if (vm.analyzing) {
                Box(Modifier.fillMaxSize().background(Linen.copy(alpha = 0.85f)), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Mascot(140.dp)
                        CircularProgressIndicator(color = ForestSage)
                        Text("Майстор Ежко разглежда вещта…", color = TextPrimary)
                    }
                }
            }
        }
        AppBottomBar(active = activeTab, onSelect = { tab ->
            when (tab) {
                Tab.Home -> vm.route = Route.Home
                Tab.Ideas -> vm.route = Route.Ideas
                Tab.Scan -> chooser = true
                Tab.Hub -> { vm.route = Route.Hub; vm.loadHub() }
                Tab.Profile -> { vm.route = Route.Profile; vm.refreshProfile() }
            }
        })
    }

    if (chooser) {
        AlertDialog(
            onDismissRequest = { chooser = false },
            title = { Text("Снимай вещ") },
            text = { Text("Направи снимка или избери от галерията.", color = TextMuted) },
            confirmButton = {
                TextButton(onClick = { chooser = false; cameraPermission.launch(Manifest.permission.CAMERA) }) { Text("Камера") }
            },
            dismissButton = {
                TextButton(onClick = { chooser = false; pickImage.launch("image/*") }) { Text("Галерия") }
            },
        )
    }
}
