$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$sdk = "$env:LOCALAPPDATA\Android\Sdk"
$buildTools = "$sdk\build-tools\35.0.0"
$platformJar = "$sdk\platforms\android-35\android.jar"

$aapt2 = "$buildTools\aapt2.exe"
$d8 = "$buildTools\d8.bat"
$zipalign = "$buildTools\zipalign.exe"
$apksigner = "$buildTools\apksigner.bat"

$buildDir = "$root\build"
if (Test-Path $buildDir) { Remove-Item -Recurse -Force $buildDir }
New-Item -ItemType Directory -Path "$buildDir\compiled" -Force | Out-Null
New-Item -ItemType Directory -Path "$buildDir\gen" -Force | Out-Null
New-Item -ItemType Directory -Path "$buildDir\classes" -Force | Out-Null
New-Item -ItemType Directory -Path "$buildDir\dex" -Force | Out-Null

# 1. Compile resources
& $aapt2 compile --dir "$root\res" -o "$buildDir\compiled\res.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }

# 2. Link resources & generate R.java + base APK
& $aapt2 link `
  -o "$buildDir\unaligned.apk" `
  -I $platformJar `
  --manifest "$root\AndroidManifest.xml" `
  --java "$buildDir\gen" `
  "$buildDir\compiled\res.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

# 3. Compile Java sources (target Java 11 for d8 compatibility)
$javaFiles = @(
  "$root\src\tech\inducodes\claimnetra\MainActivity.java",
  "$buildDir\gen\tech\inducodes\claimnetra\R.java"
)
& javac --release 11 -classpath $platformJar -d "$buildDir\classes" @javaFiles
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

# 4. Convert .class files to classes.dex
$classFiles = Get-ChildItem "$buildDir\classes" -Recurse -Filter "*.class" | ForEach-Object { $_.FullName }
& $d8 --release --min-api 24 --lib $platformJar --output "$buildDir\dex" @classFiles
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

# 5. Add classes.dex into unaligned.apk
$pythonExe = Join-Path (Split-Path -Parent $root) "backend\venv\Scripts\python.exe"
& $pythonExe -c "import zipfile; z = zipfile.ZipFile(r'$buildDir\unaligned.apk', 'a'); z.write(r'$buildDir\dex\classes.dex', 'classes.dex'); z.close()"
if ($LASTEXITCODE -ne 0) { throw "zip append classes.dex failed" }

# 6. Zipalign
& $zipalign -f -p 4 "$buildDir\unaligned.apk" "$buildDir\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

# 7. Create keystore if missing and sign APK
$keytool = (Get-ChildItem "C:\Program Files\Java" -Recurse -Filter "keytool.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
if (-not $keytool) { $keytool = "keytool" }
$keystore = "$root\claimnetra.jks"
if (-not (Test-Path $keystore)) {
  & $keytool -genkeypair -v `
    -keystore $keystore `
    -alias claimnetra `
    -keyalg RSA -keysize 2048 -validity 10000 `
    -storepass claimnetra123 -keypass claimnetra123 `
    -dname "CN=ClaimNetra, OU=Engineering, O=Meridian Services, L=Hyderabad, ST=TS, C=IN"
  if ($LASTEXITCODE -ne 0) { throw "keytool failed" }
}

$outApk = Join-Path (Split-Path -Parent $root) "frontend\public\ClaimNetra.apk"
New-Item -ItemType Directory -Path (Split-Path -Parent $outApk) -Force | Out-Null

& $apksigner sign `
  --ks $keystore `
  --ks-key-alias claimnetra `
  --ks-pass pass:claimnetra123 `
  --key-pass pass:claimnetra123 `
  --out $outApk `
  "$buildDir\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "apksigner failed" }

& $apksigner verify $outApk
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed" }

Write-Host "APK_BUILT_OK: $outApk ($((Get-Item $outApk).Length) bytes)"
