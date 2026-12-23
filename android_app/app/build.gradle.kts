plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.geoquest.maps"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.geoquest.maps"
        minSdk = 24
        targetSdk = 34
        versionCode = 20
        versionName = "1.9.1"

        // Canlı Render.com (və ya öz serverinizin) HTTPS URL-si
        val serverUrl = (project.findProperty("GEOQUEST_URL") as String?)
            ?: "https://geoquest-maps.onrender.com"
        buildConfigField("String", "SERVER_URL", "\"$serverUrl\"")
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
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
        buildConfig = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.12.0")
    implementation("androidx.appcompat:appcompat:1.6.1")
    implementation("androidx.activity:activity-ktx:1.8.2")
    implementation("androidx.work:work-runtime-ktx:2.9.0")
}
