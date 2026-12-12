# Static evidence in `game_scarlett_master.exe` (audio path)

Read-only scans of the game exe (`strings` + disassembly with capstone). File offsets are
important because the exe is a heavily modified Xbox PE; RVAs below use the PE's own sections
(`.text` VA 0x1000 / raw 0x400).

## Audio-related strings

| string | offset | note |
| --- | --- | --- |
| `audio/speechevents.meta` | – | speech-event metadata table (dialogue → event mapping) |
| `audioconfig.dat` | – | audio config (GTA V-style) |
| `.awc` | 0x6786e97 | listed among asset extensions: `.fxc`, `.awc`, `.svc`, `.atc`, `.zsc` |
| `ADAT` | 0x10fbf5 / 0x4ee7a82 | AWC container magic, in the parser and in a `is_ADAT` helper |
| `TADA` | 0x10fbf5 | same magic byte-swapped (big-endian variant accepted) |
| `driverSettings_MixCost_PCM_GranularSubmix`, `..._PCM_Default` | – | mixer settings, not a codec selector |
| `XMA` | 1 occurrence, inside certificate/PEM text at 0x65a9c90 | **no codec string in code/data** |
| `Opus`/`Vorbis`/`MPEG`/`ADPCM` | none | — |

## AWC parser

- Helper at VA `0x4ee8680`: `cmp ecx,0x54414441 ('ADAT'); sete al; ret`.
- Main chunk parser around VA `0x110400`–`0x110720`:
  - rejects a chunk unless it is `ADAT`/`TADA` (`call 0x4ee8680`, byte-swap path at `0x110788`)
  - reads a stream table with a `0x20`-byte per-stream record (`+0x00` dword, `+0x08` word,
    `+0x0a` word, `+0x16` word, `+0x18` word, `+0x1a` word set to `0xcb58`, bytes `+0x1c,+0x1d`)
  - `mov word [r10+0x18], 0` / `word [r10+0x10], 0`, `dword [r10+0xc]=0`, `dword [r10+4]=-1`
  - reads chunk metadata through hashed lookups (`0x81f95048`, `0x21e86a3`, `0x5eb5e655`) via
    the game's asset/chunk manager (`call [rax+0x18]`, `call 0x4f13310/0x4f13260`)
- Elsewhere (`VA 0x4ee86c4`): `cmp word [rbp+0xc0], 0xc` and `[rbp+0xc2], 0xc` → a 16-bit
  format/flag field compared against **12**; the surrounding code branches into asset-specific
  paths. Format value mapping still to be confirmed against a real `.awc`.

## What this implies

- Containers are **GTA V-style AWC** (`ADAT` chunks), read by the game itself; the loader only
  sees raw archive reads.
- No codec names for Opus/Vorbis/MPEG/ADPCM in the exe → the Xbox build most likely stores **XMA**
  (hardware codec) and possibly raw **PCM**; the loader decodes XMA (`larp-formats/xma.rs`) and
  Opus is only used by the loader's generic apu emulation.
- Therefore *offline re-encoding to XMA is not possible with public tools*; replacement must either
  (a) keep the same compressed bytes and swap PCM after decode, or (b) use a PCM/other codec path
  the game's AWC reader accepts. Testing (b) needs one real `.awc` sample.
