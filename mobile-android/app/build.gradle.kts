plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

android {
    namespace = "bg.reuseai.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "bg.reuseai.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 2
        versionName = "0.2.0"
    }

    // Същите текстове на политиките като в уебсайта.
    sourceSets["main"].assets.srcDir("../../shared")

    // -PapiBaseUrl=https://api.example.com/  сменя адреса на API-то (виж build-apk.bat).
    val apiBaseUrl = providers.gradleProperty("apiBaseUrl").orNull

    buildTypes {
        debug {
            // 10.0.2.2 = компютърът-домакин, видян от Android емулатора
            buildConfigField("String", "BASE_URL", "\"${apiBaseUrl ?: "http://10.0.2.2:8000/"}\"")
        }
        release {
            isMinifyEnabled = false
            // Смени с реалния HTTPS адрес на API-то преди публикуване
            buildConfigField("String", "BASE_URL", "\"${apiBaseUrl ?: "https://api.reuse-ai.example/"}\"")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.10.00")
    implementation(composeBom)
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.compose.foundation:foundation")

    // Мрежа + сериализация
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    implementation("com.jakewharton.retrofit:retrofit2-kotlinx-serialization-converter:1.0.0")

    // Токен (JWT) и изображения
    implementation("androidx.security:security-crypto:1.1.0") // Keystore + EncryptedSharedPreferences
    implementation("io.coil-kt:coil-compose:2.7.0")

    testImplementation("junit:junit:4.13.2")

    debugImplementation("androidx.compose.ui:ui-tooling")
    debugImplementation("androidx.compose.ui:ui-tooling-preview")
}
