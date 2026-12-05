param([string]$FlutterExe = 'flutter')

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath 'android/app/src/main/AndroidManifest.xml')) {
        $scaffold = Join-Path (Get-Item ..).FullName '.runtime'
        New-Item -ItemType Directory -Force -Path $scaffold | Out-Null
        $scaffold = Join-Path $scaffold ('android-scaffold-' + [Guid]::NewGuid().ToString('N'))
        & $FlutterExe create --no-pub --platforms=android --org vn.factoryeye --project-name factoryeye_mobile $scaffold
        if ($LASTEXITCODE -ne 0) { throw 'Flutter Android scaffold creation failed.' }
        Copy-Item -LiteralPath (Join-Path $scaffold 'android') -Destination '.' -Recurse
    }

    $manifestPath = (Resolve-Path -LiteralPath 'android/app/src/main/AndroidManifest.xml').ProviderPath
    $androidNs = 'http://schemas.android.com/apk/res/android'
    $xml = [System.Xml.XmlDocument]::new()
    $xml.Load($manifestPath)
    $application = $xml.DocumentElement.SelectSingleNode('application')
    foreach ($attribute in @{
        label = 'FactoryEye AI'
        allowBackup = 'false'
        usesCleartextTraffic = 'false'
        fullBackupContent = '@xml/backup_rules'
        dataExtractionRules = '@xml/extraction_rules'
    }.GetEnumerator()) {
        $null = $application.SetAttribute($attribute.Key, $androidNs, $attribute.Value)
    }
    $internet = $xml.DocumentElement.SelectNodes('uses-permission') |
        Where-Object { $_.GetAttribute('name', $androidNs) -eq 'android.permission.INTERNET' }
    if (-not $internet) {
        $entry = $xml.CreateElement('uses-permission')
        $null = $entry.SetAttribute('name', $androidNs, 'android.permission.INTERNET')
        $null = $xml.DocumentElement.InsertBefore($entry, $application)
    }
    $xml.Save($manifestPath)
    New-Item -ItemType Directory -Force -Path 'android/app/src/main/res/xml' | Out-Null
    Copy-Item -LiteralPath 'android_config/backup_rules.xml','android_config/extraction_rules.xml' -Destination 'android/app/src/main/res/xml'
    $gradle = 'android/app/build.gradle.kts'
    if (-not (Test-Path -LiteralPath $gradle)) { throw 'A Flutter Kotlin Gradle template is required.' }
    $gradleText = Get-Content -LiteralPath $gradle -Raw
    if ($gradleText -match 'minSdk\s*=\s*flutter\.minSdkVersion') {
        $gradleText = $gradleText -replace 'minSdk\s*=\s*flutter\.minSdkVersion', 'minSdk = maxOf(23, flutter.minSdkVersion)'
    }
    $debugReleaseSigning = '(?m)^[ \t]*signingConfig\s*=\s*signingConfigs\.getByName\("debug"\)[ \t]*\r?\n'
    $gradleText = $gradleText -replace $debugReleaseSigning, ''
    if ($gradleText -notmatch 'minSdk\s*=\s*maxOf\(23,\s*flutter\.minSdkVersion\)') {
        throw 'Verify that the Android minSdk supports Flutter Secure Storage.'
    }
    [System.IO.File]::WriteAllText((Resolve-Path -LiteralPath $gradle).ProviderPath, $gradleText)
} finally {
    Pop-Location
}
