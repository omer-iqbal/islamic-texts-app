# Quality gate for every change. Run before each commit:
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File code\check.ps1           # tests, format, analyze
#   powershell -NoProfile -ExecutionPolicy Bypass -File code\check.ps1 -Phone    # + on-phone test and install
#
# -Phone needs the phone on USB with debugging allowed, and the phone claimed
# in code/docs/active-work.md (one session drives the phone at a time).
# Exit code 0 only when every step passes. Prints no source text.

param(
    [switch]$Phone,          # also run integration_test on the phone, then build and install the release APK
    [switch]$SkipPipeline    # app-only change: skip the Python tests (never for pipeline or bundle changes)
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$app = Join-Path $root 'code\app'
$pipeline = Join-Path $root 'code\pipeline'
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
$flutterBin = 'C:\flutter\bin'
if (Test-Path $flutterBin) { $env:Path = "$flutterBin;" + $env:Path }
$adb = Join-Path $env:LOCALAPPDATA 'Android\sdk\platform-tools\adb.exe'

$results = [System.Collections.Generic.List[object]]::new()
function Invoke-Step([string]$name, [scriptblock]$body) {
    Write-Host "== $name"
    $start = Get-Date
    $out = & $body 2>&1 | Out-String
    $ok = ($LASTEXITCODE -eq 0)
    $secs = [int]((Get-Date) - $start).TotalSeconds
    $tail = ($out -split "`r?`n" | Where-Object { $_.Trim() } | Select-Object -Last 4) -join "`n   "
    Write-Host "   $tail"
    $results.Add([pscustomobject]@{ Step = $name; Result = $(if ($ok) { 'PASS' } else { 'FAIL' }); Seconds = $secs })
    $global:LASTEXITCODE = 0
}

if (-not $SkipPipeline) {
    Invoke-Step 'pipeline unit tests' {
        Push-Location $pipeline
        & $python -m unittest discover -s tests
        Pop-Location
    }
}

Push-Location $app
Invoke-Step 'dart format (page width 120)' {
    cmd /c 'dart format --output=none --set-exit-if-changed lib test integration_test test_tools < NUL'
}
Invoke-Step 'flutter analyze (no issues)' { cmd /c 'flutter analyze < NUL' }
Invoke-Step 'flutter widget tests' { cmd /c 'flutter test < NUL' }

if ($Phone) {
    $serial = (& $adb devices | Select-String '\tdevice$' | Select-Object -First 1) -replace '\s.*', ''
    if (-not $serial) {
        Write-Host '== phone: no device on adb (connect USB, allow debugging)'
        $results.Add([pscustomobject]@{ Step = 'phone connected'; Result = 'FAIL'; Seconds = 0 })
    } else {
        # First the reader's edits, so that nothing is installed before they are safe on the computer.
        Invoke-Step 'pull edits from the phone' {
            & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'code\pull_edits.ps1') -Serial $serial
        }
        if ($results[-1].Result -eq 'FAIL') {
            Write-Host '== phone: the pull failed, so nothing is installed (see code\pull_edits.ps1)'
            $Phone = $false
        }
    }
    if ($serial -and $Phone) {
        # --no-uninstall: the test build updates the installed app in place (same signing key) and
        # leaves it there; uninstalling would erase the reader's study.sqlite and settings.
        Invoke-Step "integration tests on $serial" { cmd /c "flutter test integration_test --no-uninstall -d $serial < NUL" }
        Invoke-Step 'release APK build' {
            cmd /c 'flutter build apk --release --target-platform android-arm64 < NUL'
        }
        Invoke-Step 'install on phone' {
            $apk = Join-Path $root 'output\app\mushaf-study-prototype.apk'
            New-Item -ItemType Directory -Force (Split-Path $apk) | Out-Null
            Copy-Item 'build\app\outputs\flutter-apk\app-release.apk' $apk -Force
            & $adb -s $serial install -r $apk
        }
    }
}
Pop-Location

Write-Host ''
$results | Format-Table -AutoSize | Out-String | Write-Host
$failed = @($results | Where-Object Result -eq 'FAIL').Count
if ($failed) { Write-Host "CHECK FAILED: $failed step(s)"; exit 1 }
Write-Host 'CHECK PASSED'
exit 0
