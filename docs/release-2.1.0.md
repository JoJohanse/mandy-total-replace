# Release v2.1.0 — 2026-12-24 (issue #12 follow-up)

Shipped the easy-install work requested in
[#12](https://github.com/JoJohanse/mandy-total-replace/issues/12) (thanks **Vausito**).

## Release

- Release: `v2.1.0`, id `495820215`, draft=false, prerelease=false
  - https://github.com/JoJohanse/mandy-total-replace/releases/tag/v2.1.0
  - published 2026-12-24T08:21:10Z
- Tag `v2.1.0` -> commit `289605c47849163c70497b38772f2aa309548c28`
  (`feat: install.cmd / uninstall.cmd + auto-detect paths, save backup, cross-drive, v2.0.0 recovery (#12)`)
- Assets (all `uploaded`, byte size equals the local file):

| asset | size (B) | asset id |
|---|---|---|
| `mandy-voice-only-2.1.0.zip` | 933,460,681 | 933260752 |
| `mandy-total-2.1.0.zip` | 933,879,097 | 933296635 |
| `README.md` | 19,082 | 933259269 |

Zip contents: the working tree at `289605c47` without `.git`, `.alma-snapshots`
and `voice/` (the LFS model files are optional and stay in the repository).
`mandy-total-2.1.0.zip` differs only by `mod/mandy-love.asi` (same layout as v2.0.1).
`install.cmd` / `install.ps1` sit at the zip root.

## Code changes (`289605c47`)

- `install.cmd`, `uninstall.cmd`: double-click wrappers. `install.cmd` shows a
  voice-only (recommended) / voice + model swap / cancel menu; arguments are forwarded
  to `install.ps1` (`install.cmd -WithModelSwap` skips the menu). Both pause on exit.
- `install.ps1`:
  - Path detection: explicit arguments, then folders next to the repo / VODKA, then a
    bounded search of every fixed drive plus Documents, Downloads, Desktop, Saved Games.
    A VODKA candidate must contain `mods` and `vodka.exe` / `vodka-launcher.exe` (so a
    leftover `vodka-backup-*` folder is not picked), preferring the `vodka-win64` name;
    the game candidate is a folder containing `game_scarlett_master.exe`.
  - Save backup before any change: copies `GTA VI` / `GTA6` save folders found under
    `Documents\Rockstar Games`, `Saved Games`, `%LOCALAPPDATA%\Rockstar Games` or
    `%APPDATA%\Rockstar Games` to `<game>\mandy-voice-saves-backup\<yyyyMMdd-HHmmss>\`.
    `-NoSaveBackup` skips it.
  - Recovery: before packing, any missing game archive whose original is still in
    `<game>\mandy-voice-backup\` (left there by a failed v2.0.0/v2.0.1 run) is moved back
    into the game folder, so vicerpf has its base archive and no longer reports every opus
    as "is left out".
  - Cross-drive: when game and VODKA are on different drive roots, rebuilt archives are
    published to `<game>\mandy-voice-built\` and hardlinked into `pack\...`; stale copies
    in `<vodka>\mods\rpf` from an older layout are removed. If the hardlink fails, the
    installer copies the archive into the game folder and records `copyMode`.
  - State file now also records `builtRoot`, `sameDrive`, `copyMode`, `savesBackup`.
  - Script kept pure ASCII (block characters built with `[char]0x2588` / `0x2591`) and
    PowerShell 5.1 compatible.
- `uninstall.ps1`: reads `builtRoot` / `copyMode` from the state file, removes hardlinks or
  the copied rebuild, restores originals from `mandy-voice-backup`, cleans both
  `mods\rpf` and `<game>\mandy-voice-built`, removes leftover staging folders, and leaves
  the save backup in place.
- `README.md`: v2.1.0 section, double-click install instructions, updated download links
  and step list.

## Verification done locally

- `install.ps1` / `uninstall.ps1` parse cleanly (PowerShell 5.1 parser, 0 errors).
- `install.cmd -DryRun` on this machine: auto-detected VODKA and game folders, verified
  48,569 opus checksums + `vicerpf mod check` 0 errors (DryRun touches nothing).
- Detection helpers unit-tested (pick `vodka-win64` rather than `vodka-backup-*`; find
  `game_scarlett_master.exe`).
- `uninstall.ps1` sandbox-tested in three layouts (same-drive hardlink, cross-drive
  hardlink, copy fallback): originals restored, state removed, no files left behind.
- Failed-install recovery helper tested: moves the backup original back; skips when the
  backup is our own hardlink.
- Both zip uploads returned a curl 56 (server closed the TLS connection after receiving
  the body); the release asset list shows both assets `uploaded` with exact byte sizes
  and a range download returns `206`.

## Known limitation (unchanged)

Cutscene dialogue still plays Lucia's original voice in game (loader cannot redirect those
mixed-character streams at runtime; issues #1/#8/#9).
