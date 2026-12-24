# mandy-totalReplace — final delivery (v2.1.0, 2026-12-24)

Voice replacement mod for **GTA VI Xbox build 1.0.2.1** under **VODKA** (LARP-compatible loader).
Lucia's dialogue lines keep their original words, timing and lip-sync; only the audio timbre is
replaced with Mandy's voice. The model swap itself is the upstream **Mandy Love** mod by Cosatal.

> **OFFLINE / SINGLE-PLAYER ONLY.** Do not use this mod online or with an anti-cheat-enabled build.
>
> **Disk space:** the installer rebuilds `pack\story000\story000.rpf` (~20.4 GB) and
> `pack\story000_restofworld\story000_restofworld.rpf` (~198 MB) locally with vicerpf.
> This repository ships only the loose `.opus` files (~955 MB), not the full game archives.
>
> **⚠️ BACK UP YOUR GAME FILES FIRST — READ THIS BEFORE INSTALLING ⚠️**
> The installer **replaces game files** (`<game>\pack\story000\story000.rpf` and
> `<game>\pack\story000_restofworld\story000_restofworld.rpf`) by backing up the originals and
> hardlinking / redirecting to the rebuilt archives. **Make your own backup before running it** —
> do not rely solely on the installer:
>
> ```powershell
> # One-time backup of the two archives this mod replaces (run before install.ps1):
> Copy-Item "<game>\pack\story000\story000.rpf" "<game>\pack\story000\story000.rpf.orig-bak" -Force
> Copy-Item "<game>\pack\story000_restofworld\story000_restofworld.rpf" "<game>\pack\story000_restofworld\story000_restofworld.rpf.orig-bak" -Force
> ```
>
> `install.ps1` also automatically backs up the originals to `<game>\mandy-voice-backup\`
> before replacing them (step 6 below), and `uninstall.ps1` restores them from there.
> Keep at least one pristine copy outside the game folder if you can.

## What is new in v2.1.0 (2026-12-24)

Everything here was suggested in [#12](https://github.com/JoJohanse/mandy-total-replace/issues/12) by **Vausito** — thanks!

- **Double-click install: `install.cmd`** (and `uninstall.cmd`). No typing, no PowerShell policy
  flags. Double-clicking a `.ps1` does nothing on Windows; the `.cmd` runs it and asks a simple
  `1` voice-only / `2` voice + model swap / `3` cancel question. Pass arguments
  (`install.cmd -WithModelSwap`) to skip the menu.
- **Finds the game and VODKA automatically.** The installer checks next to this folder and next
  to the other path first, then the usual places on every fixed drive (plus Documents,
  Downloads, Desktop, Saved Games), and only asks you to type a path if it still cannot find
  them.
- **Copies your GTA VI saves first.** Before anything in the game folder is changed, any
  `GTA VI` / `GTA6` save folder found under `Documents\Rockstar Games`, `Saved Games`, or
  `Rockstar Games` in AppData is copied to `<game>\mandy-voice-saves-backup\<date-time>\`.
  Skip with `-NoSaveBackup`.
- **Recovers a broken earlier install.** If the original archives were left in
  `<game>\mandy-voice-backup\` by a failed v2.0.0/v2.0.1 run (the one that made the next run
  stop at "is left out"), they are put back before packing and the install continues.
- **Game and VODKA on different drives now work.** A hardlink cannot cross drives, so in that
  case the rebuilt archives are stored in `<game>\mandy-voice-built\` (on the game's own drive)
  and hardlinked into `pack\...` from there; nothing is left behind in `<vodka>\mods\rpf`. If
  even that hardlink fails, the installer copies the archive instead. The state file records
  `builtRoot` / `copyMode` so `uninstall.ps1` cleans up either layout.
- `install.ps1` stays fully usable from PowerShell, and `-DryRun` still only validates.

## What is new in v2.0.1 (2026-12-22)

- **Fixed a fatal install bug.** v2.0.0 moved the original archives into `<game>\mandy-voice-backup\`
  *before* packing, so vicerpf had no base archive and reported every opus as "left out";
  the game was left with missing archives. The originals are now backed up only **after** a
  rebuilt archive passes `vicerpf verify`, and a "left out" result aborts before the game
  folder is touched.
- **Voice only by default.** `install.ps1` now installs just `mandy-voice.asi` + `mandy-voice.ini`.
  Add `-WithModelSwap` to also install `mandy-love.asi`. The install state records the mode so
  the uninstaller only warns about save safety when a model swap was actually installed.
- **More robust logging and path handling.** `install.log` writes are retried, native stderr
  warnings no longer abort PowerShell 5.1, and missing `-Game` / `-Vodka` paths are prompted
  for instead of throwing.

> **Known limitation:** cutscene dialogue still plays Lucia's original voice in game, even
> though the cutscene stems are converted on disk — the loader cannot redirect those streams
> at runtime. This is a technical limitation, not a missing file (issues #1/#8/#9).

## What is new in v2.0.0 (2026-12-14 final)

- **New voice model `mandy6`** (see `voice/models/mandy6/` below): the whole conversion was
  redone / unified on mandy6 — **35,689 streams** differ from the genuine game
  (stage 2: 2,717 newly converted; stage 3: 32,972 legacy mandy3/mandy5 conversions re-converted
  with mandy6), on top of the stage-1 replay fix (**2,190 mis-slotted streams** repaired).
  Archive diff vs genuine: **0 added / 0 removed** (per-stream replacement only).
- **The v1.0.1 cutscene-silence scheme is removed.** The 541 silenced duplicate-dialogue stems
  are gone; cutscene dialogue is now proper per-stream mandy6 conversion (51 streams in
  `story000.cutscenes.rpf`, stage 2), so there is a single consistent scheme. The v1.0.1
  double-voice problem is instead fixed by the 2,190-stream replay repair (stage 1) — see
  `source/docs/replay-fix.md` and `source/docs/rebuild-stage1.md`.
- **restofworld included**: 4 Lucia streams in `story000_restofworld.speech.scripted.rpf`
  are converted; the delivery tree now also covers `pack\story000_restofworld\`.
- **`audio.rpf` (VOFX) is no longer shipped**: the 170 VOFX + 91 streams streams were verified
  byte-identical to genuine and are deliberately left untouched (see
  `source/docs/rebuild-stage2.md` §5.2). v1.0.1's 936-file `audio.rpf` tree is dropped.
- **Loader production config**: `mod/mandy-voice.ini` is the production build
  (`capture = 0`, `log_reads = 200`, redirect + signature patches on). The shipped
  `mandy-voice.asi` (md5 `18112bd690d297c15d3e0fa8a3b8653a`) is the currently installed build;
  `source/loader/src/` additionally carries the later diagnostic fixes
  (`filehook.rs` / `kernel_hook.rs`, see `source/docs/loader-diag-design.md`) which are **not**
  in the shipped binary — rebuild from source if you need them.
- **Model files included** for re-conversion / research (see below). Gameplay does **not**
  need Python or the model: the audio is already converted.

Verification status (see `source/docs/DELIVERY-2026-12-14.md` for the full record):
the loose tree re-packs to the accepted final archives with **per-stream-identical audio**
(the hard gate); the three-stage chained pack (`stage1 → stage2 → stage3` over the
then-current base, exactly as originally built) reproduces the final archives
**byte-for-byte** — `story000.rpf` md5 `8b611ea13390a5e219b052d05a7641a0`
(20,393,800,384 B) and `story000_restofworld.rpf` md5 `ea00d92d8057f9dad29070ecf4a4a5f6`
(198,375,120 B). A single-shot pack of the merged tree over a genuine base is per-stream
identical but its container headers differ in 6,910 bank entries (vicerpf rewrites headers
on every pack pass; the chained pack is the byte-exact path) — this does not affect what
the game plays.

## What is in this repository

```
install.cmd / uninstall.cmd   double-click wrappers (run the .ps1 files below)
mod/       mandy-voice.asi + ini (loader), mandy-love.asi (model swap, upstream project)
audio/     48,569 loose .opus files in the exact vicerpf mod-tree layout
           (pack\story000\ 48,565 + pack\story000_restofworld\ 4)
voice/models/mandy6/
           mandy6_final.pth (52.6 MB) + mandy6.index (169.5 MB, via Git LFS, see below)
           + model_info.json — for re-conversion / research only; NOT needed to play
tools/     vicerpf.exe (MIT) used to check and rebuild the archives on your machine
source/    Rust loader source, conversion/packaging scripts, docs and research notes
```

### Model files (`voice/models/mandy6/`) — optional, for creators/researchers

- `mandy6_final.pth` — mandy6 checkpoint (Applio/RVC, epoch 25 / step 1800),
  md5 `e02a7550cf1645a3ba8f937fec625228`, recommended settings: pitch 0 / rmvpe /
  protect 0.5 / index-rate 0.85.
- `mandy6.index` — FAISS index (md5 `111d71a5a1342483c6ed773a9bfb6fad`). At 169.5 MB it
  exceeds GitHub's 100 MB per-file limit (gzip only reaches ~158 MB), so it is tracked with
  **Git LFS**. Clone with LFS to get the real file:
  `git lfs pull` (or install [Git LFS](https://git-lfs.com/) before cloning).
  Without LFS the file in your working tree is a small pointer text — the game itself
  never reads it.
- `model_info.json` — provenance / training info.

**Playing the game needs none of this** — no Python, no model. The model is only for
people who want to re-convert audio themselves. See `source/docs/mandy6-eval.md`.

## Requirements

- A clean GTA VI Xbox 1.0.2.1 game folder containing `game_scarlett_master.exe`,
  `pack\story000\story000.rpf` and `pack\story000_restofworld\story000_restofworld.rpf`.
  (`audio.rpf` is no longer touched by this version.)
- VODKA installed next to the game folder (found automatically: `<game parent>\vodka-win64`, the usual places on every fixed drive, or pass `-Vodka`).
- Windows PowerShell 5.1 or PowerShell 7. No administrator rights are required.
- ~21 GB free disk space for the rebuilt archives, plus room for your own backup of the
  originals (the installer also keeps a backup in `<game>\mandy-voice-backup\`).

## Download

Ready-to-run packages are on the [v2.1.0 Release page](https://github.com/JoJohanse/mandy-total-replace/releases/tag/v2.1.0) — no `git clone` required:

- **`mandy-voice-only-2.1.0.zip`** — **recommended**. Voice replacement only: installs `mandy-voice.asi` + `mandy-voice.ini`. No model swap and no save-file dependency.
- **`mandy-total-2.1.0.zip`** — the voice replacement **plus** the Mandy Love model swap (`mandy-love.asi`). Read the save-safety steps in [Uninstall](#uninstall) before using it: a save made with the model swap active can break if the swap is later removed.

Unzip either one. Both `install.cmd` and `install.ps1` sit at the root of the extracted folder (no nested directory). Cloning this repository instead is still fully supported; from that point on the steps are identical.

## Install

> **Before running:** back up the game files this installer replaces — see the
> **⚠️ BACK UP YOUR GAME FILES FIRST** box at the top of this README.

### Easiest way: double-click `install.cmd`

In the extracted folder (or the clone), double-click **`install.cmd`** and pick:

1. voice replacement only (recommended)
2. voice + Mandy Love model swap
3. cancel

It finds the game and VODKA folders automatically, copies your saves first, then runs the same
installer as below. `uninstall.cmd` does the same for the uninstaller. You can also pass options
directly: `install.cmd -WithModelSwap`.
If Windows shows a SmartScreen prompt for a downloaded zip, use "More info → Run anyway" (the scripts are plain text; `install.cmd` only starts `install.ps1` from the same folder).

### From PowerShell

Installing from a Release zip and from a `git clone` use the **same command** below — the zip simply ships `install.ps1` at its root, just like a clone. Run it from PowerShell in that folder. **Pass both paths explicitly** (replace with your own):

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Game "D:\Games\GTA6.Xbox.v1.0.2.1-CYBERLEEK" -Vodka "D:\Games\vodka-win64"
```

If you omit `-Game` / `-Vodka`, the installer looks next to this folder, next to the other path, and then in the usual places on every fixed drive (`vodka-win64` next to the game, `Downloads`, `Desktop`, `Documents`, `Saved Games`, ...). Only when that fails does it **ask you for the path** — it never assumes a hard-coded drive letter.

> **Default = voice only.** This installs `mandy-voice.asi` + `mandy-voice.ini` only. To also swap Lucia's model to Mandy, add `-WithModelSwap`:
> `powershell -ExecutionPolicy Bypass -File .\install.ps1 -WithModelSwap -Game "..." -Vodka "..."`
>
> **Upgrading from v2.0.0 to the default voice-only package?** A leftover `mandy-love.asi` in `mods\` is left in place (the script only warns, it never deletes it, because removing it without the save-safety steps can break a save). To remove it for good, run `uninstall.ps1` first following the save-safety steps below, then reinstall.

Other options:

```powershell
# validate source and installed state without packing
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Game "..." -Vodka "..." -DryRun
```

The installer:

1. Auto-detects the VODKA and game folders: next to this folder, next to the other path, and
   in the usual places on every fixed drive (`vodka-win64`, `Downloads`, `Desktop`,
   `Documents`, `Saved Games`, ...); asks only if it cannot find them. If a failed
   v2.0.0/v2.0.1 install left the originals in `<game>\mandy-voice-backup\`, they are put
   back before packing.
2. Copies any GTA VI (`GTA VI` / `GTA6`) save folder found under `Documents\Rockstar Games`,
   `Saved Games`, or `Rockstar Games` in AppData to
   `<game>\mandy-voice-saves-backup\<date-time>\` before anything is changed. Disable with
   `-NoSaveBackup`.
3. Verifies all 48,569 `.opus` files against `checksums.sha256` before doing anything else.
4. Validates the mod tree with `vicerpf mod check` (must report **0 errors**).
5. Rebuilds the archives locally with `vicerpf mod pack` into a staging folder, showing an
   ASCII progress bar during the operation. Nothing in the game folder is moved yet; verified
   archives are published in step 6 into `<vodka>\mods\rpf\` — or, when the game and VODKA are
   on **different drives** (hardlinks cannot cross drives), into `<game>\mandy-voice-built\` on
   the game's own drive.
6. If vicerpf reports any "is left out" line, the install aborts **before** the game folder
   is touched (nothing is backed up, moved or linked). Check `pack.log` and re-run.
7. Verifies each rebuilt archive with `vicerpf verify`, then **backs up the original game
   archive to `<game>\mandy-voice-backup\` immediately before replacing it**, and links/points
   the game archive at the rebuilt copy (hardlink when possible, with a clear warning and
   loader redirect fallback otherwise; across drives a copy fallback is used if the hardlink
   fails). Existing backups and links are reused on re-run.
   (This is in addition to — not instead of — your own backup; see the box at the top.)
8. Installs `mandy-voice.asi` and `mandy-voice.ini` into `<vodka>\mods\` (voice only). With
   `-WithModelSwap`, also installs `mandy-love.asi`.
9. Prints the SHA-256 hash of each rebuilt archive.

Re-running the installer is safe: it detects an existing install, never double-backs-up, and
never deletes unrelated files. A log of each run is written to `install.log` next to the script.

Start the game through VODKA as usual. The loader writes `<vodka>\mods\mandy-voice.log`.

## LARP (optional, manual)

The supported path is VODKA. For LARP you may manually install the loader as `winmm.dll` beside
`larp.exe`, but only when no other proxy (including Mandy Love's) occupies that name. Do not run
both mods through a single `winmm.dll`. The loader redirect works from the mods folder under VODKA
without touching `winmm.dll`.

## Uninstall

Double-click `uninstall.cmd`, or run from PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
```

It removes only files and hardlinks created by the installer, restores the original archives from
`<game>\mandy-voice-backup\`, and deletes the installed loader DLL and rebuilt archives — from
`<vodka>\mods\rpf\` or, for a cross-drive install, `<game>\mandy-voice-built\`. Unrelated files
are left untouched. The pre-install save copy in `<game>\mandy-voice-saves-backup\` is also left
in place.

> **If the model swap was installed** (v2.0.1 `-WithModelSwap`, or any older install — those
> always installed `mandy-love.asi`): removing it while a save was made with the model swap
> active can break that save (Lucia's body becomes invisible). **Before uninstalling**, in game:
> 1. Set the Mandy Love mod to **OFF** in its in-game menu.
> 2. Save the game.
> 3. Load that save once.
> 4. Play once as Lucia and once as Jason, then save and exit.
>
> The uninstaller asks you to confirm these steps before it removes `mandy-love.asi` and
> `protagonist-swap.ini` / `protagonist-swap.log`. Voice-only installs skip this warning and
> leave the model-swap files alone.

## Integrity / PortWatch verification

The delivery contains a `.portwatch` marker file with this exact verify line:

```
portwatch-verify-l4lbqujcpcv2
```

`checksums.sha256` lists every binary and `.opus` file (including the model files; verify the
LFS file after `git lfs pull`). To verify locally on Windows:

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
- **mandy-voice loader and the hook code adapted from Mandy Love / Darner**: GPL-3.0-or-later
  (see `source/loader/LICENSE` and `source/loader/LICENSES.md`).
- **This project's own scripts and tools**: MITNC-1.0 (MIT + NO CLAUDE, see `LICENSE`).
- **vicerpf** (RPF9/AWC toolkit): https://github.com/0x000NULL/vicerpf — MIT, see
  `tools/vicerpf/LICENSE` and `THIRD_PARTY_NOTICES.md`.
- **Applio / RVC**: https://github.com/IAHispano/Applio — used to create the converted audio;
  the mandy6 model files in `voice/models/mandy6/` are included for research/re-conversion.

The voice conversion is derived from in-game dialogue; no new voice recordings were made. This is
a fan modification and is not affiliated with Rockstar Games or Take-Two Interactive.
