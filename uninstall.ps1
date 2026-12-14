#Requires -Version 5.1
# Uninstaller for mandy-totalReplace. Removes only files/hardlinks created by install.ps1.
[CmdletBinding()]
param(
  [string]$Vodka,
  [string]$Game
)

$ErrorActionPreference = 'Stop'
$Repo = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Vodka) { $Vodka = 'E:\GAME\GTA6\vodka-win64' }
if (-not (Test-Path -LiteralPath $Vodka)) { throw "VODKA folder not found: $Vodka (pass -Vodka)" }
$VodkaResolved = (Resolve-Path -LiteralPath $Vodka).Path

$Mods = Join-Path $VodkaResolved 'mods'
$statePath = Join-Path $Mods 'mandy-voice-install-state.json'
$state = @{}
if (Test-Path -LiteralPath $statePath) {
  try { $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json -AsHashtable } catch { $state = @{} }
}
if (-not $Game -and $state.ContainsKey('game')) { $Game = $state['game'] }
if (-not $Game) {
  $parent = Split-Path -Parent $VodkaResolved
  $exe = Get-ChildItem -LiteralPath $parent -Filter 'game_scarlett_master.exe' -File -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($exe) { $Game = $exe.DirectoryName } else { throw "Game folder not found; pass -Game." }
}
if (-not (Test-Path -LiteralPath $Game)) { throw "Game folder not found: $Game" }
$GameResolved = (Resolve-Path -LiteralPath $Game).Path
$Rpf = Join-Path $Mods 'rpf'
$Backup = Join-Path $GameResolved 'mandy-voice-backup'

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
if ($state.ContainsKey('archives')) { $archives = @($state['archives']) }

foreach ($rel in $archives) {
  $built = Join-Path $Rpf $rel
  $gamePath = Join-Path $GameResolved $rel
  $backupPath = Join-Path $Backup $rel
  Remove-IfHardlinkTo $gamePath $built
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
  if (Test-Path -LiteralPath $built) {
    Remove-Item -LiteralPath $built -Force
    Write-Host "Removed built archive: $built"
  }
}

# Remove only the mod's own files. Logs and unrelated mods are left in place.
foreach ($name in @('mandy-voice.asi', 'mandy-voice.ini', 'mandy-love.asi')) {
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

# Remove now-empty rpf directories only.
foreach ($dir in @((Join-Path $Rpf 'pack\story000'), (Join-Path $Rpf 'pack\story000_restofworld'), (Join-Path $Rpf 'pack'), $Rpf)) {
  if (Test-Path -LiteralPath $dir) {
    $remaining = @(Get-ChildItem -LiteralPath $dir -Force -ErrorAction SilentlyContinue)
    if ($remaining.Count -eq 0) { Remove-Item -LiteralPath $dir -Force; Write-Host "Removed empty directory: $dir" }
  }
}

if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath -Force }
Write-Host 'Uninstall complete. The game uses its original archives again.'
