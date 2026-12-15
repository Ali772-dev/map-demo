plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val appUrl: String = (project.findProperty("APP_URL") as String?)
    ?.trim()
    ?.ifEmpty { null }
    ?: "https://geoquest-maps.onrender.com/locations/map/"

android {
    namespace = "com.geoquest.maps"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.geoquest.maps"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0.0"

        buildConfigField("String", "APP_URL", "\"$appUrl\"")
    }

    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.2")
}
