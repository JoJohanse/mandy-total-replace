# Loader architecture notes (verified against larpcity/larp source)

Sparse clone used for reference: `E:\GAME\GTA6\_downloads\larp-src` (GPL-3.0, `crates/larp-hle/src`,
`crates/larp-formats/src`, `docs/` only).

## How GTA VI runs under LARP / VODKA

- `larp.exe`/`vodka.exe` patches a **copy** of `game_scarlett_master.exe`, maps it into **its own
  process**, binds every import to LARP's High-Level Emulation (HLE) runtime, then runs the title's
  entry point. So game code and loader code share one address space — which is why a plugin DLL can
  find the game image and detour its functions (this is what the Mandy Love mod does).
- Consequence for mods: hooking can target **either side** — the game's code or the loader's HLE
  functions (both live in the same process).

## Audio pipeline in the loader

- `crates/larp-hle/src/modules/audio.rs` — the title-side audio API surface.
- `crates/larp-hle/src/modules/apu.rs` — "apu" audio processing unit emulation: XMA/Opus packet
  decode into PCM, ring buffers, context words (`channels()`, `rate()`), `larp-apu` worker threads.
- `crates/larp-hle/src/modules/dsp.rs` — convolution reverb.
- `crates/larp-formats/src/xma.rs` — **XMA2 decoder only (no encoder)**; expects the compressed
  packets plus a metadata block the title supplies (`xmadata` wording in tests).
- `crates/larp-formats/src` has **no `.awc` parser and no RPF parser** — the *game* parses
  `audio.rpf` and the `.awc` containers itself, then feeds packets to the apu API.

## File I/O surface (the interesting seam)

`crates/larp-hle/src/modules/files.rs` exports, among others:

```
ReadFile, CreateFileW, CreateFileA, CreateFile2, GetFileSize(Ex)W, SetFilePointer(Ex),
fread, fopen/_wfopen, _open, FindFirstFile(Ex)W, MoveFileExW, ...
```

- `CreateFile*` rewrites the title's Xbox path to a host path (drive mount), then calls the real
  kernel32 function.
- `ReadFile` wraps the host read; note the comment about overlapped reads completing later.
- The module also has a `trace()` helper: `tracing::trace!(path=..., host=..., "title path: passed
  to the host")` — file paths are only logged at **trace** level, and release VODKA caps the log at
  info (`LARP_LOG`), so path tracing needs a diagnostics build.
- Because `audio.rpf` is read through this surface, a plugin can detour `ReadFile` (or the game's
  IAT entries) and observe `(handle → path, offset, length)` for every archive read. That gives us a
  way to *dump* the audio assets the game actually consumes and to *serve* replacement bytes, with
  no offline RPF9 parser required.

## Why this matters for voice replacement

| Approach | Feasibility | Blocking unknown |
| --- | --- | --- |
| Offline unpack `audio.rpf`, rewrite `.awc`, repack | needs RPF9 table decode + container format | RPF9 entry table (likely encrypted), `.awc` codec field |
| Runtime read redirection of `audio.rpf` | hook `ReadFile`/`CreateFile2` in-process | need offset↔asset mapping; replacement data must be valid for the game's `.awc` parser |
| In-loader PCM swap at `apu` submit | hook HLE apu API | XMA re-encode impossible (decoder only); PCM/Opus path must exist in the game |
| Real-time voice conversion in-process | huge latency/CPU risk | not realistic for dialogue banks |

Primary plan: **runtime read redirection** (or a small offline repack) + **offline RVC conversion**
of each dialogue stream; the game's own `.awc` parser must accept the re-encoded streams.
