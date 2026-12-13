# mandy-totalReplace — final delivery

Voice replacement mod for **GTA VI Xbox build 1.0.2.1** under **VODKA** (LARP-compatible loader).
Lucia's dialogue lines keep their original words, timing and lip-sync; only the audio timbre is
replaced with Mandy's voice. The model swap itself is the upstream **Mandy Love** mod by Cosatal.

> **OFFLINE / SINGLE-PLAYER ONLY.** Do not use this mod online or with an anti-cheat-enabled build.
>
> **Disk space:** the installer generates about **48 GB** of rebuilt RPF archives locally
> (`audio.rpf` ~28.5 GB and `story000.rpf` ~19.8 GB). This repository ships only the ~417 MB
> of converted Ogg Opus files, not the full game archives.

## What is in this repository

```
mod/       mandy-voice.asi + ini (loader), mandy-love.asi (model swap, upstream project)
audio/     40,426 loose .opus files in the exact vicerpf mod-tree layout
           (39,885 converted Lucia lines + 541 silenced duplicate cutscene
           dialogue stems, see v1.0.1 below)
tools/     vicerpf.exe (MIT) used to check and rebuild the archives on your machine
source/    Rust loader source, conversion/packaging scripts, docs and research notes
```

The repository deliberately excludes raw extracted WAVs, converted WAVs, model checkpoints,
training data, build artifacts and game files. End users do not need Python, Rust or a voice
model: the audio is already converted.

## v1.0.1 — double-voice fix

GTA VI stores cutscene dialogue twice: as per-line speech banks (which this mod replaces with
Mandy) **and** as a continuous mixed dialogue stem (`c`) inside the 582 multichannel banks of
`story000.cutscenes`. Vanilla plays both copies (a subtle echo); with only the per-line banks
replaced, cutscenes played Mandy **and** the original Lucia voice one after the other.

This version silences the dialogue stem of every cutscene scene that actually carries dialogue
(541 of 582 banks; pure ambience/music scenes are untouched), so each line plays exactly once —
the replaced per-line audio. Other characters keep their original per-line voices; scene music
(`l`/`r`) and ambience stems (`ad`) are untouched.

## Requirements

- A clean GTA VI Xbox 1.0.2.1 game folder containing `game_scarlett_master.exe`,
  `audio.rpf` and `pack\story000\story000.rpf`.
- VODKA installed next to the game folder (default: `E:\GAME\GTA6\vodka-win64`).
- Windows PowerShell 5.1 or PowerShell 7. No administrator rights are required.
- ~48 GB free disk space plus ~48 GB for the original archives if you want a backup kept.

## Install

Run from PowerShell in this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Options:

```powershell
# specify paths explicitly
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Game "D:\Games\GTA6.Xbox.v1.0.2.1-CYBERLEEK" -Vodka "D:\Games\vodka-win64"

# VOFX only (audio.rpf, ~14 files) for a quick first test
powershell -ExecutionPolicy Bypass -File .\install.ps1 -VofxOnly

# validate source and installed state without packing
powershell -ExecutionPolicy Bypass -File .\install.ps1 -DryRun
```

The installer:

1. Auto-detects the game folder (searching for `game_scarlett_master.exe` near the VODKA folder)
   and the VODKA folder.
2. Verifies all 40,426 `.opus` files against `checksums.sha256` before doing anything else.
3. Validates the mod tree with `vicerpf mod check` (must report **0 errors**).
4. Rebuilds the archives locally with `vicerpf mod pack` into `<vodka>\mods\rpf\`, showing an ASCII
   progress bar during the operation.
5. Backs up original game archives to `<game>\mandy-voice-backup\` before replacing them, and
   links/points the game archives at the rebuilt copies (hardlink when possible, with a clear
   warning and loader redirect fallback otherwise). Existing backups and links are reused on
   re-run; no original data is deleted.
6. Installs `mandy-voice.asi`, `mandy-voice.ini` and `mandy-love.asi` into `<vodka>\mods\`.
7. Verifies the rebuilt archives with `vicerpf verify` and prints their SHA-256 hashes.

Re-running the installer is safe: it detects an existing install, never double-backs-up, and
never deletes unrelated files. A log of each run is written to `install.log` next to the script.

Start the game through VODKA as usual. The loader writes `<vodka>\mods\mandy-voice.log`.

## LARP (optional, manual)

The supported path is VODKA. For LARP you may manually install the loader as `winmm.dll` beside
`larp.exe`, but only when no other proxy (including Mandy Love's) occupies that name. Do not run
both mods through a single `winmm.dll`. The loader redirect works from the mods folder under VODKA
without touching `winmm.dll`.

## Uninstall

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

It removes only files and hardlinks created by the installer, restores the original archives from
`<game>\mandy-voice-backup\`, and deletes the installed loader/model DLLs and rebuilt `mods\rpf`
copies. Unrelated files are left untouched.

## Integrity / PortWatch verification

The delivery contains a `.portwatch` marker file with this exact verify line:

```
portwatch-verify-l4lbqujcpcv2
```

`checksums.sha256` lists every binary and `.opus` file. To verify locally on Windows:

```powershell
Get-Content .\checksums.sha256 | ForEach-Object {
  $hash, $path = $_ -split '  ', 2
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant() -eq $hash) { 'OK   ' + $path }
  else { 'FAIL ' + $path }
}
```

## Credits and licences

- **Mandy Love** (model swap): https://github.com/Cosatal/Mandy-love — by **Cosatal**, GPL-3.0-or-later.
  It is built on **Sweet-Victory's Protagonist Swap Mod** and uses callhook code derived from
  **Darner / TrustNo1**. We did **not** write the model-swap mod; the compiled `mandy-love.asi` is
  included with attribution under its own licence. Its character/clothing tables also credit
  **KLVS and Z-ROX** and the **Modmee Character Editor** (see `source/docs/NOTICE-Z-ROX.md`).
- **mandy-voice loader and this project's scripts**: GPL-3.0-or-later (see `LICENSE`). The hook
  technique is adapted from Mandy Love / Darner; see `source/loader/LICENSES.md`.
- **vicerpf** (RPF9/AWC toolkit): https://github.com/0x000NULL/vicerpf — MIT, see
  `tools/vicerpf/LICENSE` and `THIRD_PARTY_NOTICES.md`.
- **Applio / RVC**: https://github.com/IAHispano/Applio — used to create the converted audio;
  not bundled here.

The voice conversion is derived from in-game dialogue; no new voice recordings were made. This is
a fan modification and is not affiliated with Rockstar Games or Take-Two Interactive.
