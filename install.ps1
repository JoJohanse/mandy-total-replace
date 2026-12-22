#Requires -Version 5.1
# One-click installer for mandy-totalReplace (final delivery).
# No administrator rights are assumed. Source data is read-only; all writes go to the
# VODKA mods folder, the game folder backup/links, and a log beside this script.
[CmdletBinding()]
param(
  [string]$Vodka,
  [string]$Game,
  [switch]$DryRun,        # validate source and state, do not pack or install
  [switch]$NoHardlink,    # skip game-folder hardlinks and rely on the loader redirect
  [switch]$WithModelSwap  # also install mandy-love.asi (default: voice only)
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$Log = Join-Path $Repo 'install.log'
$AudioDir = Join-Path $Repo 'audio'
$ModBinDir = Join-Path $Repo 'mod'
$Vicerpf = Join-Path $Repo 'tools\vicerpf\vicerpf.exe'
$Checksums = Join-Path $Repo 'checksums.sha256'
$ExpectedCount = 48569
$ArchiveRel = @('pack\story000\story000.rpf', 'pack\story000_restofworld\story000_restofworld.rpf')

function Write-Log([string]$Message) {
  $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
  # install.log can be held briefly by an editor or antivirus; retry before giving up.
  $attempt = 0
  while ($true) {
    $attempt++
    try {
      Add-Content -LiteralPath $Log -Value $line -Encoding UTF8 -ErrorAction Stop
      break
    } catch {
      if ($attempt -ge 5) { throw }
      Start-Sleep -Milliseconds 100
    }
  }
  Write-Host $line
}

function Write-Progress-Bar([int]$Percent, [string]$Stage) {
  $p = [Math]::Max(0, [Math]::Min(100, $Percent))
  $filled = [int][Math]::Floor($p / 2)
  $bar = ('█' * $filled) + ('░' * (50 - $filled))
  $text = "`r[{0}] {1,3}% | stage: {2}" -f $bar, $p, $Stage
  $pad = 72 - $text.Length
  if ($pad -gt 0) { $text += (' ' * $pad) }
  [Console]::Write($text)
}

function Complete-Progress-Bar([string]$Stage) {
  Write-Progress-Bar 100 $Stage
  [Console]::WriteLine('')
}

function Test-Hardlink([string]$Path, [string]$Target) {
  try {
    $a = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    $b = Get-Item -LiteralPath $Target -Force -ErrorAction Stop
    if ($a.PSProvider.Name -ne 'FileSystem' -or $b.PSProvider.Name -ne 'FileSystem') { return $false }
    $keyA = '{0}:{1}:{2}' -f $a.Length, $a.LastWriteTimeUtc.Ticks, $a.CreationTimeUtc.Ticks
    $keyB = '{0}:{1}:{2}' -f $b.Length, $b.LastWriteTimeUtc.Ticks, $b.CreationTimeUtc.Ticks
    return ($keyA -eq $keyB -and $a.LinkType -eq 'HardLink')
  } catch { return $false }
}

function Resolve-Game([string]$Start, [string]$VodkaPath) {
  if ($Start) {
    if (Test-Path -LiteralPath (Join-Path $Start 'game_scarlett_master.exe')) { return (Resolve-Path -LiteralPath $Start).Path }
  }
  $roots = @()
  if ($VodkaPath) { $roots += (Split-Path -Parent $VodkaPath) }
  foreach ($root in ($roots | Select-Object -Unique)) {
    if (-not (Test-Path -LiteralPath $root)) { continue }
    $exe = Get-ChildItem -LiteralPath $root -Filter 'game_scarlett_master.exe' -File -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($exe) { return $exe.DirectoryName }
  }
  return $null
}

# Resolve VODKA first, then the game. Never hard-code a drive letter: detect near this
# repository, and ask the user interactively if detection fails.
function Read-Path([string]$Prompt, [string]$RequiredChild) {
  while ($true) {
    $answer = (Read-Host $Prompt).Trim().Trim('"')
    if (-not $answer) { Write-Host 'Empty input, try again.'; continue }
    if (-not (Test-Path -LiteralPath $answer)) { Write-Host "Path not found: $answer"; continue }
    if ($RequiredChild -and -not (Test-Path -LiteralPath (Join-Path $answer $RequiredChild))) {
      Write-Host "Missing $RequiredChild in $answer"; continue
    }
    return (Resolve-Path -LiteralPath $answer).Path
  }
}

if (-not $Vodka) {
  $repoParent = Split-Path -Parent $Repo
  foreach ($candidate in @((Join-Path $repoParent 'vodka-win64'), (Join-Path $Repo 'vodka-win64'))) {
    if ((Test-Path -LiteralPath $candidate) -and (Test-Path -LiteralPath (Join-Path $candidate 'mods'))) {
      $Vodka = $candidate
      break
    }
  }
}
if (-not $Vodka -or -not (Test-Path -LiteralPath $Vodka)) {
  if ($Vodka) { Write-Host "VODKA folder not found: $Vodka" -ForegroundColor Yellow }
  $Vodka = Read-Path 'Enter the VODKA folder path (e.g. ...\vodka-win64)' 'mods'
}
$VodkaResolved = (Resolve-Path -LiteralPath $Vodka).Path
if (-not $Game) { $Game = Resolve-Game '' $VodkaResolved }
if (-not $Game -or -not (Test-Path -LiteralPath (Join-Path $Game 'game_scarlett_master.exe'))) {
  if ($Game) { Write-Host "Game folder not found (missing game_scarlett_master.exe): $Game" -ForegroundColor Yellow }
  $Game = Read-Path 'Enter the game folder path (containing game_scarlett_master.exe)' 'game_scarlett_master.exe'
}
$GameResolved = (Resolve-Path -LiteralPath $Game).Path
$Exe = Join-Path $GameResolved 'game_scarlett_master.exe'
$Mods = Join-Path $VodkaResolved 'mods'
$Rpf = Join-Path $Mods 'rpf'
$Backup = Join-Path $GameResolved 'mandy-voice-backup'
$Marker = Join-Path $Mods 'mandy-voice-install-state.json'
$StageDir = Join-Path $Rpf 'mandy-voice-stage'
$installMode = if ($WithModelSwap) { 'withModelSwap' } else { 'voiceOnly' }
Write-Log "Mode: $installMode"
Write-Log "Repo: $Repo"
Write-Log "Game: $GameResolved"
Write-Log "VODKA: $VodkaResolved"
Write-Log "Backup: $Backup"
Write-Log "Built archives target: $Rpf"
Write-Host ''
Write-Host '*** BACKUP WARNING *** This installer replaces <game>\pack\story000\story000.rpf and' -ForegroundColor Yellow
Write-Host '    <game>\pack\story000_restofworld\story000_restofworld.rpf. Originals are backed up to' -ForegroundColor Yellow
Write-Host "    $Backup before replacement. Please also keep your own backup (see README.md). ***" -ForegroundColor Yellow
Write-Host ''

foreach ($p in @($AudioDir, $ModBinDir, $Vicerpf, $Checksums, $Exe)) {
  if (-not (Test-Path -LiteralPath $p)) { throw "Missing required path: $p" }
}

# -- Stage 1: integrity of the loose audio tree -------------------------------------------------
Write-Progress-Bar 1 'verifying audio manifest'
$allFiles = @(Get-ChildItem -LiteralPath $AudioDir -File -Recurse -Filter '*.opus' -ErrorAction Stop)
if ($allFiles.Count -ne $ExpectedCount) {
  throw "Audio file count is $($allFiles.Count), expected $ExpectedCount"
}
$checksumMap = @{}
foreach ($line in (Get-Content -LiteralPath $Checksums)) {
  if ($line -match '^([0-9a-fA-F]{64})  (.+)$') { $checksumMap[$Matches[2]] = $Matches[1].ToLowerInvariant() }
}
$i = 0
foreach ($file in $allFiles) {
  $i++
  if (($i % 500) -eq 0 -or $i -eq $allFiles.Count) {
    Write-Progress-Bar ([int](2 + 28 * $i / $allFiles.Count)) 'verifying audio checksums'
  }
  $rel = 'audio/' + $file.FullName.Substring($AudioDir.Length + 1).Replace('\', '/')
  if (-not $checksumMap.ContainsKey($rel)) { throw "Checksum missing for $rel" }
  $actual = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $checksumMap[$rel]) { throw "Checksum mismatch: $rel" }
}
Complete-Progress-Bar "audio verified ($ExpectedCount files)"
Write-Log "Verified $ExpectedCount opus files against checksums.sha256"

# -- Stage 2: validate tree with vicerpf --------------------------------------------------------
Write-Progress-Bar 31 'vicerpf mod check'
# Native stderr warnings become ErrorRecords in PowerShell 5.1; with $ErrorActionPreference
# = 'Stop' they would abort the install. Ignore them here and trust $LASTEXITCODE instead.
$prevEAP = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
  & $Vicerpf --exe $Exe mod check $GameResolved $AudioDir 2>&1 | ForEach-Object { Write-Log "vicerpf check: $_" }
  $checkExit = $LASTEXITCODE
} finally {
  $ErrorActionPreference = $prevEAP
}
if ($checkExit -ne 0) { throw "vicerpf mod check failed (exit $checkExit)" }
Write-Log 'vicerpf mod check: 0 errors'

if ($DryRun) {
  Complete-Progress-Bar 'dry run complete'
  Write-Log 'DryRun: no archives built, nothing installed'
  return
}

# -- Stage 3: pre-flight / idempotency ----------------------------------------------------------
New-Item -ItemType Directory -Force -Path $Mods, $Rpf, $Backup | Out-Null

# Always pack into a staging folder so a previous run's hardlinks/backup are never overwritten.
if (Test-Path -LiteralPath $StageDir) { Remove-Item -LiteralPath $StageDir -Recurse -Force }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

# ConvertFrom-Json -AsHashtable does not exist on Windows PowerShell 5.1. Use a
# PSCustomObject everywhere (5.1 + 7) and guard against an empty/invalid state file.
$state = [pscustomobject]@{}
if (Test-Path -LiteralPath $Marker) {
  try {
    $parsed = Get-Content -LiteralPath $Marker -Raw | ConvertFrom-Json
    if ($parsed) { $state = $parsed }
  } catch { }
}

function Backup-Original([string]$GamePath, [string]$Rel) {
  $backupPath = Join-Path $Backup $Rel
  if (Test-Path -LiteralPath $backupPath) {
    Write-Log "Backup already exists: $backupPath"
    return $backupPath
  }
  if (-not (Test-Path -LiteralPath $GamePath)) { return $null }
  $built = Join-Path $Rpf $Rel
  if ((Test-Path -LiteralPath $built) -and (Test-Hardlink $GamePath $built)) {
    Write-Log "Game archive is already our hardlink, not backing it up: $GamePath"
    return $null
  }
  $parent = Split-Path -Parent $backupPath
  New-Item -ItemType Directory -Force -Path $parent | Out-Null
  Move-Item -LiteralPath $GamePath -Destination $backupPath -Force
  Write-Log "Backed up original archive: $GamePath -> $backupPath"
  return $backupPath
}

# Do NOT back up / move the originals here: vicerpf needs them as the base for packing.
# Moving them before Stage 4 makes every opus "left out" and leaves the game with missing
# archives. Backup happens in Stage 5, only after a replacement has been verified.
$archiveJobs = @($ArchiveRel)

# -- Stage 4: pack archives locally into staging -------------------------------------------------
# vicerpf writes into the staging folder. Run it in a background job so the bar can report
# real output sizes while the long rebuild is in progress.
$expectedApprox = @{ 'pack\story000\story000.rpf' = 20.4GB; 'pack\story000_restofworld\story000_restofworld.rpf' = 0.2GB }
$totalExpected = 0L
foreach ($rel in $archiveJobs) { $totalExpected += [int64]$expectedApprox[$rel] }
$packLog = Join-Path $Repo 'pack.log'
$packJob = Start-Job -ScriptBlock {
  param($vicerpf, $exe, $game, $audio, $rpf, $log)
  & $vicerpf --exe $exe mod pack $game $audio -o $rpf *>&1 | Out-File -LiteralPath $log -Encoding UTF8
  # 'exit N' inside Start-Job leaves JobStateInfo.Reason null on PS 5.1, so a non-zero
  # vicerpf exit was silently treated as success. Throw so Reason is populated.
  if ($LASTEXITCODE -ne 0) { throw "vicerpf mod pack failed (exit $LASTEXITCODE)" }
} -ArgumentList $Vicerpf, $Exe, $GameResolved, $AudioDir, $StageDir, $packLog

Write-Progress-Bar 35 'packing story000.rpf'
$tick = 0
while ($packJob.State -eq 'Running') {
  $total = 0L
  foreach ($rel in $archiveJobs) {
    $p = Join-Path $StageDir $rel
    if (Test-Path -LiteralPath $p) { $total += (Get-Item -LiteralPath $p).Length }
  }
  $pct = [int](35 + 50 * [Math]::Min(1.0, ($total / [double]$totalExpected)))
  Write-Progress-Bar $pct 'packing story000.rpf / story000_restofworld.rpf'
  $tick++
  if ($tick -eq 1 -or ($tick % 60) -eq 0) { Write-Log "Packing in progress ($pct%)" }
  Start-Sleep -Milliseconds 500
}
Receive-Job -Job $packJob | ForEach-Object { Write-Log "vicerpf pack: $_" }
$packExit = $packJob.ChildJobs[0].JobStateInfo.Reason
Remove-Job -Job $packJob -Force
if (Test-Path -LiteralPath $packLog) {
  $packLines = @(Get-Content -LiteralPath $packLog)
  $leftOut = @($packLines | Where-Object { $_ -match 'is left out' }).Count
  Write-Log "vicerpf pack log: $($packLines.Count) lines, $leftOut 'is left out' lines"
  foreach ($line in ($packLines | Select-Object -First 15)) { Write-Log "vicerpf pack: $line" }
  if ($leftOut -gt 0) {
    throw "Nothing was replaced in the game folder: vicerpf reported $leftOut 'is left out' line(s) (see $packLog). The game folder was not touched."
  }
}
if ($packExit) { throw "vicerpf mod pack failed: $($packExit.Message)" }
Complete-Progress-Bar 'archives packed'
Write-Log 'vicerpf mod pack completed'

# -- Stage 5: verify staged archives, then publish into mods\rpf ---------------------------------
Write-Progress-Bar 87 'verifying rebuilt archives'
foreach ($rel in $archiveJobs) {
  $staged = Join-Path $StageDir $rel
  if (-not (Test-Path -LiteralPath $staged)) { throw "Rebuilt archive missing in staging: $staged" }
  # Same native-stderr safeguard as Stage 2.
  $prevEAP = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    & $Vicerpf --exe $Exe verify $staged 2>&1 | ForEach-Object { Write-Log "verify $rel : $_" }
    $verifyExit = $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $prevEAP
  }
  if ($verifyExit -ne 0) { throw "vicerpf verify failed for $rel (exit $verifyExit)" }
  $hash = (Get-FileHash -LiteralPath $staged -Algorithm SHA256).Hash.ToLowerInvariant()
  Write-Log "SHA256 $rel : $hash"
  # Only now that a verified replacement exists is it safe to move the pristine original
  # out of the game folder. If pack/verify failed above, the game folder stays untouched.
  $gamePath = Join-Path $GameResolved $rel
  Backup-Original $gamePath $rel | Out-Null
  $final = Join-Path $Rpf $rel
  if (Test-Path -LiteralPath $final) { Remove-Item -LiteralPath $final -Force }
  $parent = Split-Path -Parent $final
  New-Item -ItemType Directory -Force -Path $parent | Out-Null
  Move-Item -LiteralPath $staged -Destination $final -Force
  Write-Log "Published archive: $final"
}
if (Test-Path -LiteralPath $StageDir) { Remove-Item -LiteralPath $StageDir -Recurse -Force }

# -- Stage 6: install loader and model swap -----------------------------------------------------
Write-Progress-Bar 93 'installing loader'
# Voice only is the default; the model swap is opt-in because removing it can break saves.
$loaderFiles = @('mandy-voice.asi', 'mandy-voice.ini')
if ($WithModelSwap) { $loaderFiles += 'mandy-love.asi' }
if (-not $WithModelSwap) {
  $leftoverLove = Join-Path $Mods 'mandy-love.asi'
  if (Test-Path -LiteralPath $leftoverLove) {
    Write-Host 'NOTE: mandy-love.asi from a previous model-swap install is still present. This run is voice-only and leaves it in place; see README "Uninstall" for the save-safe removal steps.' -ForegroundColor Yellow
  }
}
foreach ($name in $loaderFiles) {
  $src = Join-Path $ModBinDir $name
  $dst = Join-Path $Mods $name
  $srcHash = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
  if ((Test-Path -LiteralPath $dst) -and ((Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash -eq $srcHash)) {
    Write-Log "Already installed: $dst"
  } else {
    Copy-Item -LiteralPath $src -Destination $dst -Force
    Write-Log "Installed: $dst"
  }
}
Get-ChildItem -LiteralPath $Mods -Filter 'vicerpf_mods.dll' -ErrorAction SilentlyContinue | ForEach-Object {
  $disabled = $_.FullName + '.disabled'
  if (-not (Test-Path -LiteralPath $disabled)) {
    Rename-Item -LiteralPath $_.FullName -NewName ($_.Name + '.disabled') -Force
    Write-Log "Disabled conflicting vicerpf loader: $($_.Name)"
  }
}

# -- Stage 7: point game at rebuilt archives ----------------------------------------------------
if (-not $NoHardlink) {
  foreach ($rel in $archiveJobs) {
    $built = Join-Path $Rpf $rel
    $backupPath = Join-Path $Backup $rel
    $gamePath = Join-Path $GameResolved $rel
    if (Test-Hardlink $gamePath $built) { Write-Log "Hardlink already in place: $gamePath"; continue }
    if (-not (Test-Path -LiteralPath $gamePath) -and (Test-Path -LiteralPath $backupPath)) {
      try {
        New-Item -ItemType HardLink -Path $gamePath -Target $built -Force -ErrorAction Stop | Out-Null
        Write-Log "Created hardlink: $gamePath -> $built"
      } catch {
        Write-Log "WARNING: hardlink failed for $gamePath ($($_.Exception.Message)). Original is safe in $backupPath; loader redirect will be used."
      }
    } elseif (Test-Path -LiteralPath $gamePath) {
      # The game-path file is our own previous rebuild (pristine originals were moved to
      # $Backup after verification, just before publishing), so it is superseded: replace
      # it with a hardlink to the freshly built archive so both paths stay the same data.
      try {
        Remove-Item -LiteralPath $gamePath -Force
        New-Item -ItemType HardLink -Path $gamePath -Target $built -Force -ErrorAction Stop | Out-Null
        Write-Log "Re-pointed stale game archive to the new build: $gamePath"
      } catch {
        Write-Log "WARNING: could not re-point $gamePath ($($_.Exception.Message)); loader redirect will be used. Old copy is safe in $backupPath."
      }
    }
  }
} else {
  Write-Log 'NoHardlink: skipped game-folder links; loader redirect will be used.'
}

# Never assign new properties directly on a PSCustomObject: under Set-StrictMode
# Latest, PS 5.1 throws "property not found" for keys that do not exist yet (first
# install, or upgrade from v1 which has no 'mode'). Copy existing keys into an
# ordered dictionary first, then overwrite the ones we own; unrelated keys survive.
$outState = [ordered]@{}
if ($state -and $state.PSObject) {
  foreach ($prop in $state.PSObject.Properties) { $outState[$prop.Name] = $prop.Value }
}
$outState['installed'] = $true
$outState['mode'] = $installMode
$outState['game'] = $GameResolved
$outState['vodka'] = $VodkaResolved
$outState['archives'] = $archiveJobs
$outState['time'] = (Get-Date).ToString('o')
$outState | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Marker -Encoding UTF8

Complete-Progress-Bar 'install complete'
Write-Log 'Install complete. Start the game through VODKA. See mods\mandy-voice.log for details.'
