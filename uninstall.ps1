#Requires -Version 5.1
# Uninstaller for mandy-totalReplace. Removes only files/hardlinks created by install.ps1.
[CmdletBinding()]
param(
  [string]$Vodka,
  [string]$Game
)

$ErrorActionPreference = 'Stop'
$Repo = Split-Path -Parent $MyInvocation.MyCommand.Path
# Same resolution rule as install.ps1: no hard-coded drive letter. Detect near this
# repository, then ask the user if detection fails.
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

# Remember whether -Vodka was explicitly supplied: an explicit path must win over state.vodka.
$vodkaWasExplicit = [bool]$Vodka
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
$Mods = Join-Path $VodkaResolved 'mods'
$statePath = Join-Path $Mods 'mandy-voice-install-state.json'

# ConvertFrom-Json -AsHashtable does not exist on Windows PowerShell 5.1. Use a
# PSCustomObject everywhere (5.1 + 7); read keys via .PSObject.Properties['name'].
$state = [pscustomobject]@{}
if (Test-Path -LiteralPath $statePath) {
  try {
    $parsed = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    if ($parsed) { $state = $parsed }
  } catch { }
}
# An explicit -Vodka wins; only fall back to the path recorded by install.ps1
# (valid and different) when the user did not specify one on the command line.
$vodkaProp = $state.PSObject.Properties['vodka']
if (-not $vodkaWasExplicit -and $vodkaProp -and $vodkaProp.Value -and (Test-Path -LiteralPath $vodkaProp.Value)) {
  $recordedVodka = (Resolve-Path -LiteralPath $vodkaProp.Value).Path
  if ($recordedVodka -ne $VodkaResolved) {
    $VodkaResolved = $recordedVodka
    $Mods = Join-Path $VodkaResolved 'mods'
    $statePath = Join-Path $Mods 'mandy-voice-install-state.json'
    if (Test-Path -LiteralPath $statePath) {
      try {
        $parsed = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        if ($parsed) { $state = $parsed }
      } catch { }
    }
  }
}

# Voice-only installs have no model swap to warn about. Older installs have no 'mode' key
# but always installed mandy-love.asi, so treat those as model-swap installs (conservative).
$modeProp = $state.PSObject.Properties['mode']
$installMode = if ($modeProp) { [string]$modeProp.Value } else { 'withModelSwap' }
$hasModelSwap = ($installMode -ne 'voiceOnly')
if ($hasModelSwap) {
  Write-Host ''
  Write-Host '*** MANDY LOVE: SAVE SAFETY BEFORE UNINSTALL ***' -ForegroundColor Yellow
  Write-Host 'Removing mandy-love.asi while a save was made with the model swap active can break' -ForegroundColor Yellow
  Write-Host 'that save (Lucia body becomes invisible). In game, do this first:' -ForegroundColor Yellow
  Write-Host '  1. Set the Mandy Love mod to OFF in its in-game menu.' -ForegroundColor Yellow
  Write-Host '  2. Save the game.' -ForegroundColor Yellow
  Write-Host '  3. Load that save once.' -ForegroundColor Yellow
  Write-Host '  4. Play once as Lucia and once as Jason, then save and exit.' -ForegroundColor Yellow
  Write-Host 'Only then is it safe to remove the model swap.' -ForegroundColor Yellow
  $confirm = Read-Host 'Have you completed all four steps? Type YES to continue, anything else to abort'
  if ($confirm -ne 'YES') {
    Write-Host 'Aborted. Nothing was changed.'
    return
  }
}
if (-not $Game) {
  $gameProp = $state.PSObject.Properties['game']
  if ($gameProp -and $gameProp.Value -and (Test-Path -LiteralPath $gameProp.Value)) { $Game = $gameProp.Value }
}
if (-not $Game) {
  $parent = Split-Path -Parent $VodkaResolved
  $exe = Get-ChildItem -LiteralPath $parent -Filter 'game_scarlett_master.exe' -File -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($exe) { $Game = $exe.DirectoryName }
}
if (-not $Game -or -not (Test-Path -LiteralPath $Game)) {
  if ($Game) { Write-Host "Game folder not found: $Game" -ForegroundColor Yellow }
  $Game = Read-Path 'Enter the game folder path' ''
}
$GameResolved = (Resolve-Path -LiteralPath $Game).Path
$Rpf = Join-Path $Mods 'rpf'
$Backup = Join-Path $GameResolved 'mandy-voice-backup'

# v2.1.0+ records where the rebuilt archives live. When the game and VODKA are on different
# drives they are kept in <game>\mandy-voice-built; older installs kept them in mods\rpf.
$BuiltRoot = $Rpf
$builtProp = $state.PSObject.Properties['builtRoot']
if ($builtProp -and $builtProp.Value) { $BuiltRoot = [string]$builtProp.Value }
$copyProp = $state.PSObject.Properties['copyMode']
$copyMode = [bool]($copyProp -and $copyProp.Value -eq $true)

function Remove-IfHardlinkTo([string]$Path, [string]$Target) {
  if (-not (Test-Path -LiteralPath $Path)) { return }
  try {
    $a = Get-Item -LiteralPath $Path -Force
    $b = Get-Item -LiteralPath $Target -Force -ErrorAction Stop
    if ($a.LinkType -eq 'HardLink' -and $a.Length -eq $b.Length -and $a.LastWriteTimeUtc -eq $b.LastWriteTimeUtc) {
      Remove-Item -LiteralPath $Path -Force
      Write-Host "Removed hardlink: $Path"
      return
    }
  } catch { }
  Write-Host "Left untouched (not our hardlink): $Path"
}

# Archives that may have been backed up / linked. (v1 installs may also list audio.rpf in state.)
$archives = @('pack\story000\story000.rpf', 'pack\story000_restofworld\story000_restofworld.rpf')
$archivesProp = $state.PSObject.Properties['archives']
if ($archivesProp) { $archives = @($archivesProp.Value) }

foreach ($rel in $archives) {
  $built = Join-Path $BuiltRoot $rel
  $legacyBuilt = Join-Path $Rpf $rel
  $gamePath = Join-Path $GameResolved $rel
  $backupPath = Join-Path $Backup $rel
  Remove-IfHardlinkTo $gamePath $built
  if (-not [string]::Equals($legacyBuilt, $built, [System.StringComparison]::OrdinalIgnoreCase)) {
    Remove-IfHardlinkTo $gamePath $legacyBuilt
  }
  # Copy fallback (used only when a hardlink was not possible across drives): the file in
  # the game folder is a plain copy of our rebuilt archive, with the original in $backupPath.
  if ($copyMode -and (Test-Path -LiteralPath $gamePath) -and (Test-Path -LiteralPath $backupPath)) {
    Remove-Item -LiteralPath $gamePath -Force
    Write-Host "Removed copied rebuilt archive from game folder: $gamePath"
  }
  if (Test-Path -LiteralPath $backupPath) {
    if (-not (Test-Path -LiteralPath $gamePath)) {
      $parent = Split-Path -Parent $gamePath
      New-Item -ItemType Directory -Force -Path $parent | Out-Null
      Move-Item -LiteralPath $backupPath -Destination $gamePath -Force
      Write-Host "Restored original archive: $gamePath"
    } else {
      Write-Host "Original already present, backup kept: $backupPath"
    }
  }
  foreach ($p in @($built, $legacyBuilt)) {
    if (Test-Path -LiteralPath $p) {
      Remove-Item -LiteralPath $p -Force
      Write-Host "Removed built archive: $p"
    }
  }
}

# Remove only the mod's own files. Logs and unrelated mods are left in place.
foreach ($name in @('mandy-voice.asi', 'mandy-voice.ini', 'mandy-love.asi')) {
  if ($name -eq 'mandy-love.asi' -and -not $hasModelSwap) {
    $keepLove = Join-Path $Mods $name
    if (Test-Path -LiteralPath $keepLove) { Write-Host "Left untouched (voice-only install, no save-risk warning needed): $keepLove" }
    continue
  }
  $p = Join-Path $Mods $name
  if (Test-Path -LiteralPath $p) {
    $src = Join-Path (Join-Path $Repo 'mod') $name
    $remove = $true
    if (Test-Path -LiteralPath $src) {
      $remove = ((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -eq (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash)
    }
    if ($remove) {
      Remove-Item -LiteralPath $p -Force
      Write-Host "Removed: $p"
    } else {
      Write-Host "Left untouched (different file): $p"
    }
  }
}

# Mandy Love's runtime config/log are only safe to delete after the save-safety steps
# above were confirmed. Voice-only installs leave them alone and say so explicitly.
if ($hasModelSwap) {
  foreach ($name in @('protagonist-swap.ini', 'protagonist-swap.log')) {
    $p = Join-Path $Mods $name
    if (Test-Path -LiteralPath $p) {
      Remove-Item -LiteralPath $p -Force
      Write-Host "Removed: $p"
    }
  }
} else {
  $kept = @()
  foreach ($name in @('protagonist-swap.ini', 'protagonist-swap.log')) {
    $p = Join-Path $Mods $name
    if (Test-Path -LiteralPath $p) { $kept += $p }
  }
  if ($kept.Count -gt 0) { Write-Host ("Left in place: " + ($kept -join ', ')) }
}

# Leftover staging folders from an interrupted install.
foreach ($stageDir in @((Join-Path $BuiltRoot 'mandy-voice-stage'), (Join-Path $Rpf 'mandy-voice-stage'))) {
  if (Test-Path -LiteralPath $stageDir) {
    Remove-Item -LiteralPath $stageDir -Recurse -Force
    Write-Host "Removed leftover staging folder: $stageDir"
  }
}

# Remove now-empty directories we may have created, only.
$emptyDirs = @(
  (Join-Path $Rpf 'pack\story000'), (Join-Path $Rpf 'pack\story000_restofworld'), (Join-Path $Rpf 'pack'), $Rpf,
  (Join-Path $GameResolved 'mandy-voice-built\pack\story000'),
  (Join-Path $GameResolved 'mandy-voice-built\pack\story000_restofworld'),
  (Join-Path $GameResolved 'mandy-voice-built\pack'),
  (Join-Path $GameResolved 'mandy-voice-built')
)
foreach ($dir in ($emptyDirs | Select-Object -Unique)) {
  if (Test-Path -LiteralPath $dir) {
    $remaining = @(Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue)
    if ($remaining.Count -eq 0) { Remove-Item -LiteralPath $dir -Force; Write-Host "Removed empty directory: $dir" }
  }
}

if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath -Force }
Write-Host 'Uninstall complete. The game uses its original archives again.'
$savesProp = $state.PSObject.Properties['savesBackup']
if ($savesProp -and $savesProp.Value -and (Test-Path -LiteralPath $savesProp.Value)) {
  Write-Host "Your pre-install save copy was kept: $($savesProp.Value)"
}
