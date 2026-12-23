param(
    [string]$ServerUrl = "https://geoquest-maps.onrender.com"
)

$env:JAVA_HOME = "D:\Android\jdk17"
$env:ANDROID_HOME = "D:\Android\Sdk"
$env:GRADLE_USER_HOME = "D:\Android\gradle_cache"
$env:PATH = "$env:JAVA_HOME\bin;$env:ANDROID_HOME\platform-tools;$env:PATH"

Push-Location "$PSScriptRoot\android_app"
& "D:\Android\gradle\bin\gradle.bat" assembleDebug "-PGEOQUEST_URL=$ServerUrl"
$exitCode = $LASTEXITCODE
Pop-Location

if ($exitCode -eq 0) {
    Copy-Item "$PSScriptRoot\android_app\app\build\outputs\apk\debug\app-debug.apk" "$PSScriptRoot\GeoQuest.apk" -Force
    Copy-Item "$PSScriptRoot\android_app\app\build\outputs\apk\debug\app-debug.apk" "$PSScriptRoot\locations\static\locations\GeoQuest.apk" -Force
    Write-Host "`nHAZIR! APK yaradildi: $PSScriptRoot\GeoQuest.apk (Server: $ServerUrl)" -ForegroundColor Green
} else {
    Write-Host "`nAPK derlemesinde xeta bas verdi!" -ForegroundColor Red
    exit $exitCode
}
