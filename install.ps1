#Requires -Version 5.1
# Easy installer for mandy-totalReplace (v2.1.0).
# Double-click install.cmd, or run this file from PowerShell. No administrator rights are
# assumed. Source data is read-only; all writes go to the VODKA mods folder (or, when the game
# and VODKA are on different drives, a mandy-voice-built folder inside the game folder), the
# game folder backup/links, the save backup, and a log beside this script.
[CmdletBinding()]
param(
  [string]$Vodka,
  [string]$Game,
  [switch]$DryRun,        # validate source and state, do not pack or install
  [switch]$NoHardlink,    # skip game-folder hardlinks and rely on the loader redirect
  [switch]$WithModelSwap, # also install mandy-love.asi (default: voice only)
  [switch]$NoSaveBackup   # skip the pre-install copy of the GTA VI save folder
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

# Unicode block characters are built from code points so this script stays pure ASCII and
# renders the same on Windows PowerShell 5.1 with any default code page.
$script:BarFull = [string][char]0x2588
$script:BarEmpty = [string][char]0x2591

function Write-Progress-Bar([int]$Percent, [string]$Stage) {
  $p = [Math]::Max(0, [Math]::Min(100, $Percent))
  $filled = [int][Math]::Floor($p / 2)
  $bar = ($script:BarFull * $filled) + ($script:BarEmpty * (50 - $filled))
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

function Test-VodkaDir([string]$Path) {
  if (-not $Path) { return $false }
  return ((Test-Path -LiteralPath $Path) -and (Test-Path -LiteralPath (Join-Path $Path 'mods')))
}

function Test-GameDir([string]$Path) {
  if (-not $Path) { return $false }
  return ((Test-Path -LiteralPath $Path) -and (Test-Path -LiteralPath (Join-Path $Path 'game_scarlett_master.exe') -PathType Leaf))
}

# A real VODKA install has its executables; a leftover vodka-backup-* folder only has mods.
function Test-VodkaInstall([string]$Path) {
  if (-not (Test-VodkaDir $Path)) { return $false }
  return ((Test-Path -LiteralPath (Join-Path $Path 'vodka.exe')) -or (Test-Path -LiteralPath (Join-Path $Path 'vodka-launcher.exe')))
}

# Folder names that never contain a game/VODKA install and are expensive to walk.
$script:PruneDirNames = @(
  'windows', 'program files', 'program files (x86)', 'programdata', 'users',
  '$recycle.bin', 'system volume information', 'perflogs', 'recovery', 'msocache',
  'config.msi', 'documents and settings', 'appdata', 'node_modules', '.git',
  'windowsapps', 'winsxs', 'boot', 'efi', 'intel', 'amd', 'nvidia', 'onedrivetemp',
  '.alma-snapshots'
)

function Get-SearchRoots {
  $roots = @()
  foreach ($drive in [System.IO.DriveInfo]::GetDrives()) {
    try {
      if ($drive.IsReady -and $drive.DriveType -eq [System.IO.DriveType]::Fixed) {
        $roots += $drive.RootDirectory.FullName
      }
    } catch { }
  }
  if ($env:USERPROFILE) {
    foreach ($sub in @('', 'Downloads', 'Desktop', 'Documents', 'Saved Games', 'Games')) {
      $p = if ($sub) { Join-Path $env:USERPROFILE $sub } else { $env:USERPROFILE }
      if ($p -and (Test-Path -LiteralPath $p)) { $roots += $p }
    }
  }
  return @($roots | Select-Object -Unique)
}

function Find-DirsBounded {
  param(
    [string[]]$Roots,
    [int]$MaxDepth,
    [scriptblock]$Predicate,
    [int]$Limit = 1
  )
  $found = New-Object 'System.Collections.Generic.List[string]'
  foreach ($root in $Roots) {
    if (-not $root) { continue }
    if (-not (Test-Path -LiteralPath $root)) { continue }
    $stack = New-Object 'System.Collections.Generic.Stack[object]'
    $stack.Push(@($root, 0))
    while (($stack.Count -gt 0) -and ($found.Count -lt $Limit)) {
      $frame = $stack.Pop()
      $dir = [string]$frame[0]
      $depth = [int]$frame[1]
      if ($depth -ge $MaxDepth) { continue }
      $subs = $null
      try { $subs = [System.IO.Directory]::GetDirectories($dir) } catch { continue }
      foreach ($sub in $subs) {
        try {
          if (([System.IO.File]::GetAttributes($sub) -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
          $name = [System.IO.Path]::GetFileName($sub)
          if ($script:PruneDirNames -contains $name.ToLowerInvariant()) { continue }
          if (& $Predicate $sub) {
            $found.Add($sub)
            if ($found.Count -ge $Limit) { break }
            continue
          }
          $stack.Push(@($sub, ($depth + 1)))
        } catch { }
      }
    }
    if ($found.Count -ge $Limit) { break }
  }
  return $found.ToArray()
}

# Look for a vodka* folder (with a mods folder) next to, or up to 3 levels above, a folder.
function Find-VodkaNear([string]$StartDir) {
  $dir = $StartDir
  for ($level = 0; $level -lt 4; $level++) {
    if (-not $dir -or -not (Test-Path -LiteralPath $dir)) { break }
    $subs = $null
    try { $subs = [System.IO.Directory]::GetDirectories($dir) } catch { $subs = $null }
    if ($subs) {
      $fallbackHit = $null
      foreach ($sub in $subs) {
        try {
          $leaf = [System.IO.Path]::GetFileName($sub)
          if ($leaf -notmatch '(?i)^vodka') { continue }
          if (-not (Test-VodkaDir $sub)) { continue }
          if ($leaf.ToLowerInvariant() -eq 'vodka-win64' -and (Test-VodkaInstall $sub)) { return $sub }
          if ((Test-VodkaInstall $sub) -and -not $fallbackHit) { $fallbackHit = $sub }
        } catch { }
      }
      if ($fallbackHit) { return $fallbackHit }
    }
    $parent = Split-Path -Parent $dir
    if (-not $parent -or $parent -eq $dir) { break }
    $dir = $parent
  }
  return $null
}

function Resolve-GameNear([string]$VodkaPath) {
  $roots = @()
  if ($VodkaPath) { $roots += (Split-Path -Parent $VodkaPath) }
  $roots += (Split-Path -Parent $Repo)
  foreach ($root in ($roots | Select-Object -Unique)) {
    if (-not $root -or -not (Test-Path -LiteralPath $root)) { continue }
    $exe = Get-ChildItem -LiteralPath $root -Filter 'game_scarlett_master.exe' -File -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($exe) { return $exe.DirectoryName }
  }
  return $null
}

# Resolve VODKA and the game without hard-coding a drive letter: explicit arguments first,
# then the folders next to this script, then the usual places on every fixed drive, and
# finally ask the user interactively.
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

$VodkaResolved = $null
if ($Vodka) {
  if (Test-VodkaDir $Vodka) { $VodkaResolved = (Resolve-Path -LiteralPath $Vodka).Path }
  else { Write-Host "VODKA folder not found (or no mods folder in it): $Vodka" -ForegroundColor Yellow }
}
if (-not $VodkaResolved -and $Game -and (Test-GameDir $Game)) {
  $near = Find-VodkaNear $Game
  if ($near) { $VodkaResolved = (Resolve-Path -LiteralPath $near).Path; Write-Host "Found VODKA next to the game folder: $VodkaResolved" }
}
if (-not $VodkaResolved) {
  $repoParent = Split-Path -Parent $Repo
  foreach ($candidate in @((Join-Path $repoParent 'vodka-win64'), (Join-Path $Repo 'vodka-win64'))) {
    if (Test-VodkaDir $candidate) { $VodkaResolved = (Resolve-Path -LiteralPath $candidate).Path; break }
  }
}
$searchRoots = $null
if (-not $VodkaResolved -or -not (Test-GameDir $Game)) { $searchRoots = Get-SearchRoots }
if (-not $VodkaResolved) {
  Write-Host 'Looking for VODKA (vodka-win64) in common locations...'
  $vodkaPred = { param($d) Test-VodkaInstall $d }
  $foundVodka = @(Find-DirsBounded -Roots $searchRoots -MaxDepth 4 -Predicate $vodkaPred -Limit 16)
  if ($foundVodka.Count -gt 0) {
    # Prefer the standard vodka-win64 folder name, then the shortest path.
    $orderedVodka = @($foundVodka | Sort-Object @{ Expression = { if ([System.IO.Path]::GetFileName($_).ToLowerInvariant() -eq 'vodka-win64') { 0 } else { 1 } } }, @{ Expression = { $_.Length } })
    $VodkaResolved = (Resolve-Path -LiteralPath $orderedVodka[0]).Path
    Write-Host "Found VODKA: $VodkaResolved"
  }
}
if (-not $VodkaResolved) {
  $VodkaResolved = Read-Path 'Enter the VODKA folder path (e.g. ...\vodka-win64)' 'mods'
}

$GameResolved = $null
if (Test-GameDir $Game) {
  $GameResolved = (Resolve-Path -LiteralPath $Game).Path
} elseif ($Game) {
  Write-Host "Game folder not found (missing game_scarlett_master.exe): $Game" -ForegroundColor Yellow
}
if (-not $GameResolved) {
  $nearGame = Resolve-GameNear $VodkaResolved
  if ($nearGame) {
    $GameResolved = (Resolve-Path -LiteralPath $nearGame).Path
    Write-Host "Found game folder: $GameResolved"
  }
}
if (-not $GameResolved) {
  Write-Host 'Looking for the GTA VI game folder in common locations...'
  $gamePred = { param($d) Test-Path -LiteralPath (Join-Path $d 'game_scarlett_master.exe') -PathType Leaf }
  $foundGame = @(Find-DirsBounded -Roots $searchRoots -MaxDepth 4 -Predicate $gamePred -Limit 1)
  if ($foundGame.Count -gt 0) {
    $GameResolved = (Resolve-Path -LiteralPath $foundGame[0]).Path
    Write-Host "Found game folder: $GameResolved"
  }
}
if (-not $GameResolved) {
  $GameResolved = Read-Path 'Enter the game folder path (containing game_scarlett_master.exe)' 'game_scarlett_master.exe'
}

$Exe = Join-Path $GameResolved 'game_scarlett_master.exe'
$Mods = Join-Path $VodkaResolved 'mods'
$Rpf = Join-Path $Mods 'rpf'
$Backup = Join-Path $GameResolved 'mandy-voice-backup'
$Marker = Join-Path $Mods 'mandy-voice-install-state.json'
$gameDrive = [System.IO.Path]::GetPathRoot($GameResolved)
$vodkaDrive = [System.IO.Path]::GetPathRoot($VodkaResolved)
$sameVolume = [string]::Equals($gameDrive, $vodkaDrive, [System.StringComparison]::OrdinalIgnoreCase)
# When the game and VODKA live on different drives a hardlink cannot cross filesystems, so the
# rebuilt archives are kept on the game's own drive and hardlinked from there (issue #12).
if ($sameVolume -or $NoHardlink) { $BuiltRoot = $Rpf } else { $BuiltRoot = Join-Path $GameResolved 'mandy-voice-built' }
$StageDir = Join-Path $BuiltRoot 'mandy-voice-stage'
$installMode = if ($WithModelSwap) { 'withModelSwap' } else { 'voiceOnly' }

Write-Log "Mode: $installMode"
Write-Log "Repo: $Repo"
Write-Log "Game: $GameResolved"
Write-Log "VODKA: $VodkaResolved"
Write-Log "Backup: $Backup"
Write-Log "Built archives root: $BuiltRoot"
if (-not $sameVolume -and -not $NoHardlink) {
  $msg = "Game and VODKA are on different drives ($gameDrive vs $vodkaDrive): rebuilt archives are stored in $BuiltRoot and hardlinked into the game folder."
  Write-Log $msg
  Write-Host $msg -ForegroundColor Yellow
}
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
New-Item -ItemType Directory -Force -Path $Mods, $Rpf, $BuiltRoot, $Backup | Out-Null

# Copy the GTA VI save folder before anything in the game folder is changed (issue #12).
function Backup-Saves {
  $documents = [Environment]::GetFolderPath('MyDocuments')
  $bases = @()
  if ($documents) {
    $bases += (Join-Path $documents 'Rockstar Games')
    $bases += $documents
  }
  if ($env:USERPROFILE) {
    $savedGames = Join-Path $env:USERPROFILE 'Saved Games'
    $bases += $savedGames
    $bases += (Join-Path $savedGames 'Rockstar Games')
  }
  if ($env:LOCALAPPDATA) { $bases += (Join-Path $env:LOCALAPPDATA 'Rockstar Games') }
  if ($env:APPDATA) { $bases += (Join-Path $env:APPDATA 'Rockstar Games') }
  $pattern = '(?i)^(GTA\s*VI|GTA6|GTAVI|Grand Theft Auto VI)'
  $saveDirs = @()
  foreach ($base in ($bases | Select-Object -Unique)) {
    if (-not $base -or -not (Test-Path -LiteralPath $base)) { continue }
    $subs = @()
    try { $subs = @(Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue) } catch { $subs = @() }
    foreach ($sub in $subs) {
      if ($sub.Name -match $pattern) { $saveDirs += $sub.FullName }
    }
  }
  $saveDirs = @($saveDirs | Select-Object -Unique)
  if ($saveDirs.Count -eq 0) {
    Write-Log 'No GTA VI save folder found in the usual places; no save copy made. Back up your saves manually if they live elsewhere.'
    return ''
  }
  $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
  $dest = Join-Path (Join-Path $GameResolved 'mandy-voice-saves-backup') $stamp
  New-Item -ItemType Directory -Force -Path $dest | Out-Null
  $copied = 0
  foreach ($dir in $saveDirs) {
    $name = Split-Path -Leaf $dir
    $target = Join-Path $dest $name
    try {
      Copy-Item -LiteralPath $dir -Destination $target -Recurse -Force -ErrorAction Stop
      $n = @(Get-ChildItem -LiteralPath $target -File -Recurse -ErrorAction SilentlyContinue).Count
      $copied += $n
      Write-Log "Copied save folder: $dir -> $target ($n files)"
    } catch {
      Write-Log "WARNING: could not copy save folder $dir : $($_.Exception.Message)"
    }
  }
  Write-Log "Save backup complete: $copied file(s) copied to $dest"
  return $dest
}

$savesBackup = ''
if (-not $NoSaveBackup) {
  try { $savesBackup = Backup-Saves } catch { Write-Log "WARNING: save backup failed: $($_.Exception.Message)" }
} else {
  Write-Log 'NoSaveBackup: skipped the save folder copy.'
}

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

# A failed v2.0.0 install moved the originals into mandy-voice-backup and then failed to pack,
# leaving the game folder without its archives (vicerpf then reports every opus as "left out").
# Put those originals back before packing so the rebuild has the base archive it needs.
function Restore-LeftoverBackup([string]$Rel) {
  $gamePath = Join-Path $GameResolved $Rel
  $backupPath = Join-Path $Backup $Rel
  if (Test-Path -LiteralPath $gamePath) { return }
  if (-not (Test-Path -LiteralPath $backupPath)) { return }
  $built = Join-Path $BuiltRoot $Rel
  if ((Test-Path -LiteralPath $built) -and (Test-Hardlink $backupPath $built)) { return }
  $parentDir = Split-Path -Parent $gamePath
  New-Item -ItemType Directory -Force -Path $parentDir | Out-Null
  Move-Item -LiteralPath $backupPath -Destination $gamePath -Force
  Write-Log "Recovered original archive from an earlier failed install: $backupPath -> $gamePath"
}
foreach ($rel in $ArchiveRel) { Restore-LeftoverBackup $rel }

function Backup-Original([string]$GamePath, [string]$Rel) {
  $backupPath = Join-Path $Backup $Rel
  if (Test-Path -LiteralPath $backupPath) {
    Write-Log "Backup already exists: $backupPath"
    return $backupPath
  }
  if (-not (Test-Path -LiteralPath $GamePath)) { return $null }
  $built = Join-Path $BuiltRoot $Rel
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

# -- Stage 5: verify staged archives, then publish into the built root --------------------------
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
  $final = Join-Path $BuiltRoot $rel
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
$copyMode = $false
if (-not $NoHardlink) {
  foreach ($rel in $archiveJobs) {
    $built = Join-Path $BuiltRoot $rel
    $backupPath = Join-Path $Backup $rel
    $gamePath = Join-Path $GameResolved $rel
    if (Test-Hardlink $gamePath $built) { Write-Log "Hardlink already in place: $gamePath"; continue }
    if (-not (Test-Path -LiteralPath $gamePath) -and (Test-Path -LiteralPath $backupPath)) {
      try {
        New-Item -ItemType HardLink -Path $gamePath -Target $built -Force -ErrorAction Stop | Out-Null
        Write-Log "Created hardlink: $gamePath -> $built"
      } catch {
        if (-not $sameVolume) {
          # Same-drive fallback below is impossible across drives; copy the rebuilt archive in.
          try {
            Copy-Item -LiteralPath $built -Destination $gamePath -Force -ErrorAction Stop
            $copyMode = $true
            Write-Log "WARNING: hardlink failed for $gamePath ($($_.Exception.Message)); copied the rebuilt archive into the game folder instead. Original is safe in $backupPath."
          } catch {
            Write-Log "WARNING: hardlink and copy both failed for $gamePath ($($_.Exception.Message)). Original is safe in $backupPath; loader redirect will be used."
          }
        } else {
          Write-Log "WARNING: hardlink failed for $gamePath ($($_.Exception.Message)). Original is safe in $backupPath; loader redirect will be used."
        }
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
        if (-not $sameVolume) {
          try {
            Copy-Item -LiteralPath $built -Destination $gamePath -Force -ErrorAction Stop
            $copyMode = $true
            Write-Log "WARNING: hardlink failed for $gamePath ($($_.Exception.Message)); copied the rebuilt archive into the game folder instead. Original is safe in $backupPath."
          } catch {
            Write-Log "WARNING: hardlink and copy both failed for $gamePath ($($_.Exception.Message)); original is safe in $backupPath."
          }
        } else {
          Write-Log "WARNING: could not re-point $gamePath ($($_.Exception.Message)); loader redirect will be used. Old copy is safe in $backupPath."
        }
      }
    }
  }
} else {
  Write-Log 'NoHardlink: skipped game-folder links; loader redirect will be used.'
}

# When the rebuilt archives live in the game folder, make sure no older build is left in
# VODKA's mods\rpf: the loader redirects anything it finds there and would shadow the new one.
if (-not [string]::Equals($BuiltRoot, $Rpf, [System.StringComparison]::OrdinalIgnoreCase)) {
  foreach ($rel in $archiveJobs) {
    $stale = Join-Path $Rpf $rel
    if (Test-Path -LiteralPath $stale) {
      try {
        Remove-Item -LiteralPath $stale -Force
        Write-Log "Removed stale rebuilt archive from VODKA mods\rpf: $stale"
      } catch {
        Write-Log "WARNING: could not remove stale archive $stale : $($_.Exception.Message)"
      }
    }
  }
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
$outState['builtRoot'] = $BuiltRoot
$outState['sameDrive'] = $sameVolume
$outState['copyMode'] = $copyMode
$outState['savesBackup'] = $savesBackup
$outState['archives'] = $archiveJobs
$outState['time'] = (Get-Date).ToString('o')
$outState | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Marker -Encoding UTF8

Complete-Progress-Bar 'install complete'
Write-Log 'Install complete. Start the game through VODKA. See mods\mandy-voice.log for details.'
