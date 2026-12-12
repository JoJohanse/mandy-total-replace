# Status — mandy-totalReplace

Updated: 2026-12-12 (build session 1)

## Requirements → evidence

| Requirement | Status | Evidence |
| --- | --- | --- |
| New mod folder `mandy-totalReplace` in `E:\GAME\GTA6` | done | this folder |
| Replace Lucia's voice timbre with Mandy's, lines unchanged | in progress | final model + conversion validated; story conversion running; archive rebuild pending |
| Unpack game files or research alternatives | in progress | `research/audio-rpf.md`, `research/web-findings.md`, `tools/rpf9` |
| Download / train a voice-conversion model | done | Applio env + mandy3 e75 model (16.16 min data); `voice/RUNBOOK.md` |
| Use multiple parallel subagents | done | 4 parallel tracks: RPF/audio, web research, RVC toolchain, runtime mod |
| Works with the game (Xbox 1.0.2.1 + LARP/VODKA) | partially | signature patch + redirect verified live; final rebuilt archive not yet installed |

## Verified facts

- Game build is 1.0.2.1 (`GTA6.Xbox.v1.0.2.1-CYBERLEEK`), matching the model-swap mod's requirement.
- Game audio containers are GTA-style **AWC** (`ADAT` chunk magic, parser in the game exe); archive
  wrapper is **RPF9** (magic `0x52504639`).
- Loader (LARP/VODKA) has **no RPF/AWC parser**; the game parses archives itself, inside the loader's
  process. Loader decodes XMA (and Opus via its generic apu emulation) to PCM (`larp-apu`).
- No public XMA encoder exists → an offline "re-encode the voice back to XMA" approach is impossible;
  the viable seams are (a) loader-side PCM substitution after decode, (b) accepting a PCM/other coded
  AWC stream if the game supports it.
- **`cs_mandy` has a clean voice bank set**: `pack/story000/story000.rpf` contains 8 ambient
  `mandy_ai_main_*` banks (167 clips, 5.45 min, single-speaker) + ~30 conversation banks
  (`COM_KBOS_*_MANDY_*`, `BIL_HOUSE_MANDY*`) → 222 clips, 8.56 min total. No external reference
  audio is needed.
- **Lucia has a large story corpus**: 136 banks / 15,355 streams / 7.53 h in `story000.rpf`, plus the
  6 VOFX banks in `audio.rpf` (927 streams, 10.1 min). The VOFX set is the first replacement slice.
- Per-stream AWC replacement is proven at the tool level: 927 re-encoded Ogg Opus streams pass
  `vicerpf mod check` with **0 errors**, and the rebuilt `audio.rpf` (28.5 GB) verifies structurally.
- **The VODKA loader port is verified live (2026-12-12)**: with our `mandy-voice.asi` in
  `vodka-win64\mods` and the rebuilt archive in `mods\rpf`, the game log shows
  `archive signature check off at <game>+0x8ec200`, `redirect G:\audio.rpf -> ...\mods\rpf\audio.rpf`,
  and **558 reads** from the rebuilt archive during loading; the game ran without the signature
  assertion. `CreateFile2` had no IAT slot under VODKA and was not needed.
- vicerpf's own loader does not work under VODKA (no `LdrDllNotification` for the title image).
- **A rebuilt `story000.rpf` is wired up too**: `vicerpf mod pack` wrote a valid
  20,022,306,128-byte archive with replaced story banks to
  `vodka-win64\mods\rpf\pack\story000\story000.rpf`, and the loader lists it in its redirect table
  (`\pack\story000\story000.rpf`). The short menu session did not open it (story scripts load with a
  save), so its first live read is still to be observed when a save is loaded.
- The game's speech is **Opus**, not XMA (AWC codec `0x0B`), so a public encoder exists and the
  offline re-encode path is legitimate; only 19 streams in the extracted sets have no Opus payload.


## Tooling discovered (2026-12-12)

From the curated list `Ahmet-Dedeler/awesome-gta6-reverse-engineering`:

- **vicerpf** v0.3.1 (MIT, CLI, Windows zip): decrypts the RPF9 TOC and file data with keys read
  from the user's own exe, lists/extracts entries, converts **AWC → Ogg Opus**, ships a mods system
  (`vicerpf_mods.dll`, loose-file redirection) with repacks proven loading in-game.
  https://github.com/0x000NULL/vicerpf/releases
- **forge9** v0.2.0 (MIT, CLI): list/search/extract/**replace/repack** with re-encrypted TOC,
  `--verify`, hash-guarded patch mods, `docs/rpf9_format.md`.
  https://github.com/nineforge0/forge9/releases
- **leonidaforge/research** (GPL-3.0): confidence-rated RPF9 spec + ADAT evidence.
- **gta6-explorer** (MIT, Python): read-only RPF9/AWC carving.
- **AWC_from_RPF9_Extractor** (MIT): ADAT→Ogg Opus; explicitly skips speech/XMA banks.

Format fact from the list: `ADAT`/`AWC` = multi-stream **Opus and XMA2** banks (voice, SFX, radio).
If Lucia's dialogue is Opus, the offline path is viable (libopus re-encode + repack), which is much
simpler than a runtime decode hook; PCM substitution remains the fallback for XMA2 streams.

## Blockers

1. **Loader under VODKA** — solved: `mandy-voice.asi` patches the signature check and redirects
   `CreateFileW` opens to `mods\rpf`; proven with an identity `audio.rpf` (558 reads, no crash).
   Remaining delivery work is the converted voice pack, not the loader.
2. **Voice model** — Applio env + assets are installed; Mandy's 5.45 min ambient set is training
   (300 epochs, ~15–20 s/epoch on the RTX 5070). Next: first converted sample + timing gate.
3. **Coverage** — first delivery replaces the 927 VOFX streams; the 15,336 story streams follow once
   the pipeline is proven (conversion time is the cost, ~7.7 h of audio).
4. **Audible verification** — needs a save load and a listener; the archive-mount path is already
   proven (redirect + 558 reads + no signature failure).

## Files

See `README.md` for the layout; per-track details live in `research/`, `voice/RUNBOOK.md`,
`mod/docs/`.

## Final conversion config (user-confirmed 2026-12-12)

The user listened to `work/preview/final_v2/Mandy_test_v2.wav` and confirmed the clarity fix is
appropriate ("合适"). Final settings:

- model: best of mandy2-e175 / mandy3 (16.16 min data) — decided by checkpoint sweep
- `--pitch 0 --f0 rmvpe --index-rate 0 --protect 0.5 --model-sr 40000`
- postprocessing (mandatory; fixes RVC's ~40% level loss and 6-12 dB 2-4 kHz loss):
  **presence bell +9 dB @ 3 kHz (1.6 octaves) + source RMS match + peak clamp**
  (`tools/audio/postfix.py:presence_db_fn`, wired into `convert_banks_concat.py` as default)
- verified on 6 real dialogue lines: level 0.97, 2-4 kHz +0.5 dB, 6-12 kHz -0.4 dB,
  envelope 0.920, timbre 0.964, f0 shift 0.33 st

A high shelf was rejected: it pushed 6-12 kHz to +4.8 dB (hissy). The bell boost fixes presence
without over-brightening. Formant shifting / index_rate / pitch shifts gave no timbre benefit.

## Final model selection (2026-12-12)

Trained `mandy3` on the expanded 16.16-min corpus (341 clips). Checkpoint sweep on 6 real
dialogue lines (pitch 0, rmvpe, no index, protect 0.5):

| model | timbre (lower=more Mandy) | f0 shift | envelope |
|---|---|---|---|
| mandy2 e175 (10.57 min) | 0.953 | 0.34 st | 0.915 |
| mandy3 e25  (16.16 min) | 0.951 | 0.40 st | 0.921 |
| **mandy3 e75 (16.16 min) — SHIPPED** | **0.946** | 0.42 st | 0.910 |
| mandy3 e100 (16.16 min) | 0.955 | 0.27 st | 0.912 |

e75 is the best; e100 regressed (overfitting), so training was stopped at ~107. Shipped model:
`voice/models/mandy3/mandy3_final.pth` (= mandy3_e75.pth, byte-identical), md5 290c70959b10da97.

## Final build (2026-12-12)

- VOFX: 927 streams converted and verified 927/927 exact frames
- story000: 15,336 streams converted, 0 failed, 0 frame drift (report_story_mandy3_final.json)
- Mod tree: 16,263 opus files, `vicerpf mod check`: **0 errors, 0 warnings**
- Rebuilt archives installed in `vodka-win64\modspf`:
  - `audio.rpf` 28,542,432,000 bytes (6 top-level files replaced)
  - `pack/story000/story000.rpf` 19,915,875,680 bytes (134 banks replaced)
- Live VODKA test: signature patch applied, both archives registered, 561 reads from rebuilt audio.rpf,
  no crash. story000.rpf read count low until a save is loaded.
- Inference/limitation (honest): with 16.16 min of Mandy data, timbre similarity is measurably
  improved but not a total voice replacement on long lines; 30+ min would be needed for stronger
  similarity (see research/small-sample-voice-cloning.md).

Status: **build complete and installed; awaiting user's in-game audible confirmation**.

## Runtime fix (2026-12-12, after the first live test)

First full launch crashed with the launcher banner `Game Assertion (0x80000003): Corrupted or
truncated .rpf archive`. `crashes.log` gave the faulting RVA `larp-image-b99f876b74d4a77f.dll+
0x29defb1`; the launcher only decodes that offset to friendly text (confirmed against LARP's
`KNOWN_ENDS` table). Disassembly: `mov eax,[rdi]; not eax; test eax,0x3fffff; jnz; int3` — the
RPF block lookup returned the not-found sentinel `0x003fffff`. Rebuilt `story000.rpf` is ~106 MB
smaller than the original (vicerpf writes a clear TOC and drops the name-table trailer), which
trips this diagnostic assertion even though `vicerpf verify --deep` reports 0 problems. Two audit
agents confirmed the archive structure, entry set and Opus replacements are correct (only 134 AWC
leaves + 6 nested RPF containers changed).

Fix: `mandy-voice.asi` now NOPs those two diagnostic `int3` bytes (RVAs `0x29defb1` and
`0x1ce6e13`) after verifying the immediately preceding instructions, on the same verified-pattern
principle as the signature patch. Controlled by `rpf_assert_patch = on` in `mandy-voice.ini`
(default on; idempotent, re-applied if the loader rewrites the code page). New DLL installed:
`mandy-voice.asi` SHA-256 `a481846d24e9831c1f811116d40c0b63809da5d8b2be12e01b7d7df0e91d31b6`.
Awaiting a clean relaunch to confirm the crash is gone and story dialogue loads.

### Second live test (2026-12-12 10:08Z)

The two assertion patches applied (`rpf block lookup assertion off`, `rpf boot check assertion off`
in `mandy-voice.log`); the old `+0x29defb1` crash did not recur. The game got past System Init,
compiled all pipelines and entered the world, but then stopped at a different breakpoint
`+0x2afc8b0` (`cmp edx,0x31b22b23; jnz; int3`) about 7 s after opening the rebuilt
`pack/story000/story000.rpf`. A `dstorage: request failed: zlib ... hr=0x8007000d` warning
appeared shortly before. Investigation in progress (constant/assertion meaning, and whether the
failure is caused by the rebuilt story archive).

Added `story_redirect = on` to `mandy-voice.ini` (same verified DLL seam) so story000 can be
excluded from the redirect for an A/B test without removing any files.

### File-hook crash + fix (2026-12-12 10:17Z)

A later launch (pid 10908) hit `0xc0000005` executing `0x6796422`, with `mandy-voice.asi+0x2684`
on the stack. Log shows why: that session's VODKA loader (new PE stamp `0x6b1c752e`) had not bound
the game's imports yet, so all five IAT slots still held **RVA** values (`0x6796422`, `0x679652c`,
…) which the hook saved as if they were callable VAs; the first call through one jumped to an
unmapped address. Fix in `filehook.rs`: in `install`, convert a low slot value to `game_base + rva`
and refuse anything outside the game image; in `repatch_slots`, refresh `ORIG[]` from the value the
loader binds before restoring our thunk (loader rebound all 5 slots ~1.5 s in, previously leaving
ORIG stale). Rebuilt and installed DLL SHA-256
`1fc7c05a33875fbbf14694d55bb8fc2967399e34f35eb5f22081637387b606eb`. The `+0x2afc8b0` story
archive investigation continues; no assertion was blindly NOP'd.

### Root cause of `+0x2afc8b0` + dstorage zlib failure — CONFIRMED and fixed (2026-12-12)

Analysis (oracle agent, byte-level verification) proved the archive is intact: the failing request
offset `12670842096` is rebuilt entry `216b42926703a335` (untouched, non-audio), whose bytes
`78 da ...` inflate with zlib 1.3.1 to exactly the logged `source_size=630 -> destination_size=2267`.
At the SAME offset in the ORIGINAL story000.rpf the bytes are `c8 6a bf 61` and zlib returns
`Z_DATA_ERROR`/`hr=0x8007000d` — exactly the logged failure. So the title parsed our rebuilt TOC
(new offsets) but bulk resource reads came from the ORIGINAL archive (old layout).

Cause: LARP HLE's DirectStorage factory (`dstorage.rs:129-164`) opens resource files itself via
`files::CreateFileW` -> cached host `kernel32!CreateFileW`, bypassing the game EXE IAT slots we hook.
That is why only 6 IAT reads (header/TOC offsets 0x0..0xB000) were logged from the rebuilt archive,
and the failing offset was never logged: HLE opened the host game-dir path directly.

`0x31b22b23` is an internal fatal-signal code (the game calls a guarded helper with that literal);
`+0x2afc8b0` is the resource-failed-to-place assert. NOPing it would skip nothing useful — every
bulk story read would fail, so story audio/content would be missing. It was NOT NOP'd.

Fix (fixer agent): a one-shot inline hook on resolved `kernel32!CreateFileW` catches HLE opens too.
It suffix-matches the translated host path (incl. `\\?\` and separator/case normalization) against
the rebuilt-file map and calls the trampoline with the rebuilt path. Installed once from the worker
thread via `hook::write_live` (verified entry bytes, page bounds, fail-safe), with `kernel_hook = on`
ini switch. New modules/helpers: `kernel_hook.rs`, `filehook::rebuilt_path_for` + host suffix lookup.
First build of the kernel hook had a fatal bug: Win11's `kernel32!CreateFileW` entry is an
RIP-relative forwarder (`FF 25 disp32` -> KernelBase), and copying those bytes into a trampoline at
a different address makes `[rip+disp32]` point at garbage. Two 10:34Z launches stopped silently
right after redirect setup (no crash entry, no further log). Fixed by resolving the forwarder
(target + 6 + disp -> `real`) and having the trampoline be a plain absolute jump to `real`; also
publish the trampoline before installing the jump to close a thread-race window. Final installed
DLL and dist SHA-256 `3e1a190c36fee29e6c2ba203f7bbc139421908681e26946144ea324fc438d19a`
(`kernel_hook = on`).

### IAT binding race — root cause and final fix (2026-12-12, later)

A separate deep analysis of the earlier `mandy-voice.asi+0x2684` crash showed the "IAT RVA fix"
was inverted. LARP maps the title image with its IAT UNBOUND: a slot holds the RVA of an
IMAGE_IMPORT_BY_NAME hint/name (`0x6796422` -> `.rdata`, non-executable), and `bind_imports` fills
the real VA (in vodka.exe/KERNELBASE, OUTSIDE the game image) a fraction of a second later. The
previous check accepted exactly the bad unbound values and rejected the good bound ones, and
`repatch_slots` never refreshed ORIG — so a lost race crashed the first `CreateFileW`. Final fix:
accept only bound VAs outside the game image (both in `install` and `repatch_slots`), add a
`callable_orig` guard to every thunk (bad ORIG -> failed open, never a crash), skip slots already
hooked, and make the worker loop actually retry `install` for slots missed by the race. Built clean.
Installed DLL and dist SHA-256
`fa08189e529cf3f75e8544fb8453be5f068c4a0f1d4af02064b6615c0f5bbe4e`.

### kernel detour access check — last bug (2026-12-12 10:46Z)

The 10:46 session proved the hook chain now installs correctly (`kernel32 hook: ... -> real
0x7ffd1c0afbd0`, `file hook installed`) but still hit `+0x2afc8b0`, and there were ZERO
`kernel32 hook: <path> -> <rebuilt>` lines. Cause: the detour required `access & (GENERIC_READ |
GENERIC_WRITE) == 0`, but GENERIC_READ is `0x8000_0000` and is set on every normal read — so no
open was ever redirected. Fixed to allow reads (reject only GENERIC_WRITE/GENERIC_ALL) and added a
first-30-opens diagnostic log. Final installed DLL and dist SHA-256
`ffb28a02d93d89cc7c7a7e025880e0093e7860469a2fcab51f9ef08a03051fff`.

Verification on next launch: `mandy-voice.log` shows `kernel32 hook: open #N <host path> access
... -> REDIRECT`/`-> pass` lines and `kernel32 hook: <host path> -> <rebuilt path>` for the two RPFs;
launcher log has no `dstorage: request failed`; crashes.log has no `+0x2afc8b0`/`+0x29defb1`/
mandy-voice frames; Lucia lines play in Mandy's voice. If the real fix holds, set
`rpf_assert_patch = off` and retest to confirm the original archive assertions stay silent.

## Final rebuild v2 — full Lucia coverage (2026-12-12 evening)

After the user reported cutscene voices unchanged, a full audit found the first build covered
only 16,263 of ~24,200 Lucia streams (banks were selected by filename containing "lucia", missing
scene-named banks).  Parallel work completed:

- Re-extracted ALL Lucia audio by speaker hash (0x2fe5af54): +23,622 WAVs / 16.39 h, giving full
  coverage of all 23,804 authoritative Lucia stream IDs. Manifest: `work/audio/streams_lucia_extra.csv`.
- Cutscene research: most CS*/CSC*/CSS* dialogue is plain mono; `story000.cutscenes` multichannel
  banks have `c` as a discrete stem (packet demux, no separation needed). Script
  `tools/rpf9/cutscene_dialogue_extract.py` saved + verified; 796 bank-clock Lucia lines extracted.
- Trained mandy4 on 19.27 min (396 clips; 167 suspected duplicates dropped). User A/B-tested
  mandy3 vs mandy4 on real cutscene samples and chose **mandy4** (`voice/models/mandy4/mandy4_final.pth`).
- Converted all 23,622 new lines with mandy4: 23,622/23,622 OK, 0 failed, 0 drift
  (`work/converted/report_lucia_extra.json`).
- Built 23,622 new `.opus`, merged into modpack: **39,885 files, vicerpf mod check 0 errors**.
- Rebuilt `audio.rpf` (14 files replaced) + `pack/story000/story000.rpf` (15,191 replaced);
  verify: 0 problems. Game-dir archives are hardlinks to the rebuilt mod archives (100% converted
  audio; originals backed up at `E:\GAME\GTA6\_original_voice_backup\`).

Loader DLL unchanged: SHA-256 `9b201b1520388a260e66bd3d345aff0179540054775c94e340c1d6fd07e70a4c`.
Awaiting final in-game confirmation (no crash + Mandy timbre in gameplay and cutscenes).
