$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src=Join-Path $root 'android/app/src/main/java/local/scenehub/mobile'
$out=Join-Path $root 'dist/media-tests'
New-Item -ItemType Directory -Path $out -Force | Out-Null
& "$env:JAVA_HOME/bin/javac.exe" -d $out "$src/MediaSource.java" "$src/ReadAhead.java" "$src/DirectPlay.java" "$PSScriptRoot/ReadAheadTest.java"
if ($LASTEXITCODE -ne 0) {throw "Media test compilation failed"}
& "$env:JAVA_HOME/bin/java.exe" -cp $out local.scenehub.mobile.ReadAheadTest
if ($LASTEXITCODE -ne 0) {throw "Media tests failed"}
