# Pulls the reader's edits from the phone (design: code/docs/reviewed-edits.md, "From the phone to the text").
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File code\pull_edits.ps1           # pull and check only
#   powershell -NoProfile -ExecutionPolicy Bypass -File code\pull_edits.ps1 -Apply    # then into data/text/ and rebuild
#
# The app copies edits.sqlite to the phone's Download/mushaf-study/ after each save (edits-1.sqlite
# and so on when Android will not let it replace an old copy). This pulls every edits*.sqlite into
# output/pulls/<time>/ and checks it with apply_edits.py --dry-run (integrity, schema version, what
# would apply and what would be held). No file on the phone is a pass: no edits yet.
#
# -Apply puts the edits into data/text/, then runs 14_text.py, t02_tafsir_db.py (the
# commentaries' verifications and pages), hadith_db.py (the hadith's Arabic) and app_bundle.py. Commit data/text/
# afterwards ("Text: ..."), after the gate. check.ps1 -Phone runs this without -Apply first, so that
# nothing is installed over the phone before its edits are safe on the computer.
#
# Exit code 0 when the pull (and -Apply) worked. Prints no text: counts and addresses only.

param(
    [switch]$Apply,
    [string]$Serial
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$adb = Join-Path $env:LOCALAPPDATA 'Android\sdk\platform-tools\adb.exe'
$phoneDir = '/sdcard/Download/mushaf-study'

if (-not $Serial) {
    $Serial = (& $adb devices | Select-String '\tdevice$' | Select-Object -First 1) -replace '\s.*', ''
}
if (-not $Serial) { Write-Host 'pull: no phone on adb (connect USB, allow debugging)'; exit 1 }

$listing = & $adb -s $Serial shell "ls $phoneDir 2>/dev/null"
$names = @($listing | ForEach-Object { $_.Trim() } | Where-Object { $_ -match '^edits(-\d+)?\.sqlite$' })
if ($names.Count -eq 0) { Write-Host 'pull: no edits on the phone yet'; exit 0 }

$dest = Join-Path $root ('output\pulls\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force $dest | Out-Null
$files = @()
foreach ($n in $names) {
    $target = Join-Path $dest $n
    # adb prints its progress on stderr, which PowerShell would report as an error: cmd drops it.
    cmd /c "`"$adb`" -s $Serial pull `"$phoneDir/$n`" `"$target`" >nul 2>nul"
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $target)) { Write-Host "pull: could not pull $n"; exit 1 }
    $files += $target
}
Write-Host "pull: $($files.Count) file(s) kept in $dest"

$script = Join-Path $root 'code\pipeline\apply_edits.py'
if (-not $Apply) {
    & $python -I $script @files --dry-run
    exit $LASTEXITCODE
}
& $python -I $script @files
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -I (Join-Path $root 'code\pipeline\14_text.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -I (Join-Path $root 'code\pipeline\t02_tafsir_db.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -I (Join-Path $root 'code\pipeline\hadith_db.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -I (Join-Path $root 'code\pipeline\app_bundle.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'pull: applied. Run the gate, then commit data/text/ as "Text: ..." with the counts above.'
exit 0
