# audio.rpf / RPF9 / AWC — findings (GTA VI Xbox build 1.0.2.1)

Status: **audio extraction works**. 927 Lucia streams (10.10 min) decoded to 48 kHz mono WAV.
All work was read-only on the game directory; extracted data lives under `mandy-totalReplace/work/audio/`.

## 1. RPF9 container ("9FPR", little-endian `0x52504639`)

64-byte plaintext header, then an encrypted TOC, then payloads, then an encrypted trailer at EOF.

| off | type | meaning | audio.rpf |
|-----|------|---------|-----------|
| 0x00 | u32 | magic `9FPR` (0x52504639) | |
| 0x04 | u32 | end of head TOC == start of data region (& 0x1000-aligned in practice) | 0x1350 |
| 0x08 | u32 | TOC split (end of section B) | 0x0fb0 |
| 0x0c | u32 | trailer size at EOF (encrypted name table) | 3536 |
| 0x10 | u64 | per-archive id / salt (unique) | |
| 0x18 | u32 | `(chunk_dir_len << 16) \| 0x7a00`; chunk dir holds the TOC key descriptor | 0x00047a00 |
| 0x1c | u32 | section-B length | 0x150 |
| 0x20 | u16/u16 | column count / trailer column count | 3 / 1 |
| 0x24 | u32 | entry count (directory records included) | 103 |
| 0x28 | u32 | archive class / build tag | |
| 0x2c | u8 | index width: 1, 2 or 4 bytes | 2 |
| 0x2d | u8 | section flags (bit0 = 16-byte aligned sections) | 0x0f |
| 0x2e | u8 | TOC cipher descriptor: `>>1` selects key (1 or 4), bit0 stream mode | 0x09 → key id 0x10000001 |
| 0x30 | u32 | digest length (bytes of section B after signature chunk) | 0x10 |
| 0x34 | 12B | zero padding | |

Layout inside `[0x40, w04)`:

```
0x40  chunk directory: chunk_dir_len * 8 bytes  (first entry id=1: key+IV for the rest of the TOC)
w08   section B: chunk data (format/seek tables); ends at w04 - digest_len
w04   payload region (zero padded to 0x1000); first payload at 0x2000 for audio.rpf
EOF-w0c  encrypted trailer (per-entry names as hashes)
```

### Encryption

The TOC and the trailer are encrypted with Rockstar's **128-bit block cipher**
(16 rounds, 16 S-boxes, T-tables; an AES-like design, not AES), in **CBC** mode.
Key material is a 4340-byte key blob (`magic 0x4E3B9B8E`) selected by the
descriptor in the header; the corpus embeds 9 TOC keys (`0x10000001`, `0x10000015`..`0x1000001a`,
`1`, `0x10000002`) and 8 file-data keys (`0x10000029`..`0x10000030`) with fixed IVs.
The file-data cipher is the same design run forward, used as **AES-CTR-style stripes**
(first `head` bytes, then `enc` of every `enc+skip`, then `tail`).

Important negative results:

* The 32-byte value at `0x40..0x5f`, identical in every archive, is **not a key** — it is the
  encrypted chunk directory (same plaintext in all archives → same ciphertext).
* AES-256-ECB/CBC with that value, XOR with it, and GTA V `GTACrypto.DecryptNG`
  do not apply: it is not AES at all.
* The Rust crate `zeozeozeo/rpf9` (Unlicense) publishes the actual key blobs
  (`data/keys.bin`, `data/tables.bin`, `enc_keys.bin`, `enc_tables.bin`).
  `tools/rpf9/rpf9.py` is a Python port of that reader (see §6).

### TOC content: a column store

The decrypted TOC is a columnar table:

```
[0x40..]  24-byte column descriptors: u64 id, u32 count, u32 offset, u16 stride (u16 pad)
          idx   table: (columns - trailer_columns) * entry_count indexes, width = 0x2c
          data  area: column values, addressed by descriptor offset + index*stride
[toc_end..] trailer columns (digest etc.)
```

Column ids used by the reader:

| id | meaning |
|----|---------|
| `0x33f70dfaf2c50989` | 24-byte location record |
| `0xba180afb232d1b4b` | 20-byte compact location record (nested content) |
| `0x4eaa16dd829995bc` | 16-byte alt location |
| `0xb7076b6245d35fb5` | name hash, joaat-32 |
| `0x73bcb72dce74f11f` | name hash, MurmurHash3-x64-128 low 64 |
| `0x2d7a5d4884c5...` | chunk table (`0xe0c12d7a5d4884c5`) |
| `0x286030a358a789fb` | file cipher descriptor (key id, IV, stripes) |
| `0xb6f5bdb2c66da2e9` | digest (trailer) |

Location record (24 B): `u64 loc = units<<4 | flags<<32 | type<<40 | deflate<<48`,
`u64 stored_units`, `u64 decoded`. Offsets/sizes are in 16-byte units.

**Names are not stored as text.** Only hashes: joaat-32 (of the lowercased basename,
extension included) and the low 64 bits of MurmurHash3-x64-128. Resolving names needs a
dictionary; `OpenVI-CE-Team/GTA6-StringsDatabase` works well:

* `GTA6/ArchiveItems/audio.txt` — 4,664 basenames for audio.rpf
* `GTA6/ArchiveItems/data.txt`, `movies.txt` — same for other archives

5,127 of 7,180 audio entries resolve with `audio.txt`; the 2,053 leftovers are in
`work/audio/unresolved_hashes.csv`.

## 2. audio.rpf structure

`audio.rpf` (28.5 GB) is shallow: **103 nested RPF9 archives** (`sfx/...`), which hold
**7,283 leaf entries**, essentially all `.awc`. Top-level names resolved:

* `sfx/Core.Speech.Player` (844 MB) — 198 banks `wNNNN_ai_main_ac.awc`
* `sfx/Core.Speech.Ped` (14.2 GB) — 704 banks (ped VO; mostly unresolved names)
* `sfx/Core.Speech.VOFX` (184 MB) — 95 banks, character/effect-processed VO
* `sfx/Core.Speech.Silent` (577 KB) — 3 banks
* `Core.Metadata` (19 MB) — compiled RAGE metadata (speech events, driver settings)
* the rest is radio stations (`sfx/Core.RadioStation.*`), `Core.Score`, dispatch, ambience,
  weapons/foley/peds (`sfx/core.*`), etc.

## 3. AWC ("ADAT") banks

Header (confirmed by parsing 900+ banks):

```
0x00  'ADAT'
0x04  u16 version = 1
0x06  u16 flags      (bit0 = chunk-index table present; other bits select layout/ciphers)
0x08  u32 streamCount
0x0c  u32 dataOffset  (== header size; stream payload starts here)
0x10  u32 unknown
[flags&1]  u16 chunkIndices[streamCount]     (start record index of each stream)
0x14/0x14+2n+4   stream infos:
                 - with index table: 8 bytes/stream (ids/flags)
                 - without:          4 bytes/stream = (chunkCount<<29) | id29
chunk table:  8-byte records, GTA V packed layout:
              tag = b7, size = (u64>>28)&0x0FFFFFFF, offset = u64&0x0FFFFFFF
tags: 0x55 data (Opus), 0xA3 seektable, 0x36 peak, 0x5c animation,
      0x76 Opus format (u16 sample rate at +8; 48000), 0xFA/0x48 format chunks
data: blocks of 2048 bytes; each block = sequence of u16-LE length-prefixed Opus packets,
      zero padded to the block end
```

* **Codec is Opus**, 48 kHz, mono (speech). Not XMA, not Ogg, not ADPCM.
  TOC bytes are typically `0xF8`/`0xA0` = CELT/hybrid 20 ms frames.
* All six Lucia banks decode (927 of 927 streams).
* Non-speech banks (`sfx/core.weapons`, `Core.Score`, `sfx/core.ambience.*`) use a
  different ADAT variant (different flags/record order) that this parser does not
  decode yet; speech banks do work.

## 4. Real files extracted

| what | where |
|------|-------|
| Lucia banks (6, 11.7 MB) | `work/audio/lucia/sfx/Core.Speech.VOFX.rpf/{Lucia,lucia_01..04,breathing_bankloaded_lucia_01}.awc` |
| 8 generic `.awc` samples | `work/audio/samples/011798a7392f3d3c.rpf/*.awc` |
| 2 extra banks (Player, Ped) | `work/audio/samples/other_banks/` |
| 927 Lucia WAVs (10.10 min, 58 MB) | `work/audio/wav/lucia/<bank>/sNNN.wav` |
| Mandy banks (40, 6.68 MB) | `work/audio/mandy/` |
| 222 Mandy WAVs (8.56 min, 48 MB) | `work/audio/wav/mandy/<bank>/sNNN.wav` |
| 6 demo WAVs from Player/Ped | `work/audio/wav/other/` |
| Core.Metadata resources (18) | `work/audio/metadata/` |
| File manifest | `work/audio/manifest.csv` |
| Per-stream contracts | `work/audio/streams_lucia.csv`, `work/audio/manifest_mandy_streams.csv` |

Lucia banks: `Lucia.awc` (1.90 MB, 158 streams), `lucia_01..04` (116 streams each),
`breathing_bankloaded_lucia_01` (3.29 MB, 305 streams).

## 5. Mandy — CORRECTED

Earlier (audio.rpf only) it looked like Mandy had no voice. **Wrong.** The character's voice
lives in `pack/story000/story000.rpf`, not in `audio.rpf`:

* `mandy_ai_main_{ac,df,gi,jl,mo,pr,su,vx}.awc` — 8 ambient VO banks, 4.53 MB of her ped voice
  (same naming pattern as `lucia_*`/`jason_*` in audio.rpf).
* 30 conversation banks: `COM_KBOS_NBR_MANDY_*`, `COM_KBOS_NBRA_1*MANDY*`,
  `BIL_HOUSE_MANDY1/2`, `BIL_HOUSE_MANDY_ILO_{POS,NEG}` (neighbour/house conversations).
* 6 tiny `MANDY` (≈4 KB) single-line banks in other story archives.
* `mandy_ai_main_*` and `MANDY` hash to joaat `0x03A885E6` / murmur3-64 `E177C0435F8575B3`
  (so the earlier "no `mandy` string in audio.txt" only meant: not in audio.rpf).

**222 streams / 8.56 minutes** of Mandy audio decoded to WAV
(`work/audio/wav/mandy/`, raw banks in `work/audio/mandy/`).
`cs_mandy` (the cutscene ped swapped in by the mod) is the *same character*; the voice set is
`mandy_ai_main_*`. So Mandy reference audio is available and does not need to be sourced
externally.

### Story speech corpus (story000.rpf → 441 nested archives → 63,861 .awc)

Name-resolved entry counts across the 14 speech archives:

| speaker | banks | size |
|---------|-------|------|
| lucia | 1,673 | 651.6 MB |
| jason | 1,571 | 565.7 MB |
| mandy | 55 | 6.8 MB |

That is the real training corpus (vs. 10 min from `audio.rpf`'s VOFX banks).
28,613 entries in these archives are still unresolved (name DB incomplete).

Cutscene/scene naming: story dialogue banks are `CSC_*` (cutscene), `COM_*` (conversation),
`PTFR_*`, `ROB_VEH_*` etc. `scripted@contact_missions@com_kbos_neighb@ig5_plumbing@...`
entries are *0DRP resources*, not audio. The scene names "Pipework"/"Home Sweet Home" do not
appear in bank names; link scenes through speech events instead.

## 5b. Cross-check with vicerpf

`vicerpf 0.3.1` (MIT) agrees with this reader on `audio.rpf`: 103 entries, TOC 0x1350 ending
0xFB0, cipher 0x09, same column ids. Binary kept at `tools/vicerpf/` (LICENSE +
THIRD_PARTY_NOTICES included). It only converts AWC→Ogg when the bank is addressed inside an
archive (it rejects loose `.awc`), so the Python path is used for bulk work.

## 6. Commands

Scripts live in `tools/rpf9`; dependencies are vendored in `tools/pylibs`
(pycryptodome, numpy, PyAV — PyAV bundles FFmpeg/libopus). Run with `python -I`.

```bash
# list an archive (nested archives included, depth 1)
python -I rpf9_cli.py list E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/audio.rpf --depth 1

# extract named entries (name dictionary = OpenVI-CE audio.txt)
python -I rpf9_extract.py E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK/audio.rpf \
    E:/GAME/GTA6/mandy-totalReplace/work/audio/lucia \
    --names E:/GAME/GTA6/_downloads/gta6-stringsdb/audio.txt --filter lucia --depth 2 \
    --manifest E:/GAME/GTA6/mandy-totalReplace/work/audio/manifest_lucia.csv

# inspect / decode one bank
python -I awc.py info  <bank>.awc --limit 4
python -I awc.py decode <bank>.awc <outdir> --streams 0-3

# batch decode a directory of banks -> WAV + per-stream CSV
python -I awc_batch.py <awc_dir> <wav_dir> <streams.csv>

# manifests (files + per-stream contract)
python -I gen_manifests.py
```

## 7. What failed / remains

* AES, XOR and RPF7 `DecryptNG` on the header constant: no effect (wrong cipher family).
* Direct byte carving of audio payloads: pointless — payloads are named/hashed TOC entries,
  and `.awc` files are not zlib streams (they are `ADAT`).
* Per-stream *names* inside banks: the bank stream-info ids do not match joaat-29 of the
  `CSC_*` speech-event names from the metadata blob, so line-level labelling needs the
  compiled speech-event table decoded (see below).
* `vicerpf` release zip could not be downloaded (GitHub releases stalled at ~3.3/5.2 MB
  across retries); the Python toolchain above is self-sufficient.
* Non-speech ADAT variants (weapons/score/ambience) are not decoded.
* Bink: `movies.rpf` holds 515 `.bk2` (Bink2) videos with resolved names
  (`movies/TV/...`, `movies/FFX/...`, `movies/snapmatic/...`); Bink Audio can be extracted
  with FFmpeg's `binkaudio` decoder (the vendored PyAV exposes it), but no cutscene VO was
  found there — cutscenes are in-game.

## 8. Most promising next step

**Extract the story corpus**: `pack/story000/story000.rpf` holds 1,673 Lucia banks
(651.6 MB) and 55 Mandy banks in 14 nested speech archives. The extraction loop is the same
as the one used for `work/audio/mandy/` (open nested RPF at `entry.offset`, match
`name_hash`/`name_hash64` against `story000.txt`, `read()`, then `awc_batch.py` to WAV).
That dwarfs the 10 minutes obtained from `audio.rpf`.

Second: decode the compiled speech metadata (`Core.Metadata`, entries 3/6/15 in
`work/audio/metadata/`) which contains speech-event names such as
`CSC_DRT_FIN_GECS_SWITCHED_LUCIA_A` and speaker tables (`Lucia`, `Jason`, NPCs). Mapping
events to `(bank, stream)` yields named, story-ordered lines instead of per-bank indices.

## 5c. Mandy dataset contract (`work/audio/mandy/manifest.csv`)

222 clips, 8.56 min, **no duplicate stream hashes across banks** (0 collisions).

| kind | banks | clips | minutes | note |
|------|-------|-------|---------|------|
| `ambient` (`mandy_ai_main_*`) | 8 | 167 | 5.45 | clean single-speaker VO; primary training set |
| `conversation` (`COM_KBOS_*`, `BIL_HOUSE_*`) | 30 | 55 | 3.11 | Mandy lines inside multi-speaker scenes |

All 222 clips pass `duration >= 0.35 s and rms >= 0.02`, so the amplitude/duration filter
removes nothing. Recommendation: train on the 167 ambient clips; use the conversation clips
as held-out evaluation (they contain other speakers, so do not mix them into a clean
single-speaker corpus without diarisation).

`kind=ambient` also lists the 13 `MANDY` entries, but those resolve to **0DRP resources, not
audio** (same for the two `scripted@...ig5_plumbing_mandy` entries), so they have no clips in
the manifest.

## 5d. story000 Lucia corpus (`work/audio/streams_lucia_story.csv`)

136 `lucia*` **banks** (the other 1,537 `lucia`-named entries are `.bin`/`.zmt` resources):
**15,355 streams, 451.79 min (7.53 h)**, game-root-relative paths
(`pack/story000/story000.rpf/audio/sfx/story000.speech.player/lucia_ai_main_ac.awc`).

Largest banks by duration: `lucia_ai_main_ac` 9,933.9 s (5,887 streams, 146.8 MB),
`lucia_ai_main_gi` 6,330.5 s, `lucia_ai_main_df` 6,185.6 s, `lucia_ai_main_pr` 2,160.3 s,
`lucia_ai_main_su` 603.1 s, `lucia_ai_main_vx` 554.5 s, `lucia_ai_main_mo` 306.6 s,
`lucia_ai_main_jl` 195.7 s; then per-mission banks (`PTFR_C4_ABE_LUCIA_DEAL` 62.1 s etc.).

Proof decode: the 100 smallest banks → 202 streams / 6.6 min WAV in **27.7 s** (14x realtime)
under `work/audio/wav/lucia_story/`. Full corpus at that rate ≈ 33 min.

Commands:

```bash
python -I story_inventory.py <story000.rpf> <story000.txt> <out_prefix> --keyword lucia
python -I story_decode.py <story000.rpf> <out_prefix>_banks.csv <wavdir> --limit 100
python -I mandy_manifest.py
```

## 5e. Full story Lucia decode (done)

`story_decode.py --limit 0 --order largest` over `story000_lucia_banks.csv`:

* **136 banks** decoded, **15,336 WAVs**, **2.68 GB**, **464.46 min (7.74 h)** on disk
  (`work/audio/wav/lucia_story/<nested>/<bank>/sNNN.wav`)
* wall time **81.5 s** (~342x realtime), including reading/decompressing 651 MB of banks
* 15,336 of 15,355 manifest streams produced audio; the **19 missing streams** belong to two
  banks whose AWC uses the alternate (non-Opus) variant, flags `0xFF21`/`0xFF25`
  (`story000.syncscenes/ban_explo_mcs1_smuggler_greeting_transition_lucia.awc` 2 streams,
  `story000.script/bil_preci_int_dialogue_lucia.awc` 17 streams) — no `0x55` Opus chunks, no
  decodable payload. Likely PCM; not needed for the voice corpus.
* duration is 464.46 min decoded vs 451.79 min declared in the manifest (+2.8%): Opus is
  decoded in fixed 20 ms frames and the manifest counts the trimmed sample count.

Verification: per-bank WAV counts equal the manifest for 134/136 banks, and the WAV paths
mirror the manifest `bank` column 1:1.

## 5f. Mount path / mod-tree contract

`story000.rpf` is a **standalone file opened directly** by the game:

```
<game>/pack/story000/story000.rpf      20,022,508,672 bytes, magic 9FPR
```

It is *not* inside `packs.rpf`, `common.rpf` or `audio.rpf` (no name-hash match for
`story000`, `story000.rpf`, `pack/story000`, `pack/story000/story000.rpf` in any of them;
`pack/` subdirectories hold the per-pack `data/ttdb` folders next to the `.rpf`). The exe
resolves assets through `platform:/...` and `%s.rpf` templates, not literal pack paths.

Inside `story000.rpf`, speech lives in **nested RPF9 archives** whose stored entry names are
paths without extension, e.g. `audio/sfx/story000.speech.player` (murmur64
`64CE3DF5FAE6CD2F`, entry #170, 2,794,874,272 bytes, 3,270 entries, holds all eight
`lucia_ai_main_*` banks).

The mod loader / vicerpf convention adds `.rpf` to the nested archive in paths:

```
pack/story000/story000.rpf/audio/sfx/story000.speech.player.rpf/lucia_ai_main_ac.awc
```

`vicerpf convert` on exactly that path wrote 5,887 `.opus` files, so this is the path form
`extract`/`repack`/the mod tree use. Every manifest now carries both: `bank` = TOC name
(no suffix), `mod_path` = the `.rpf` form to mirror under the archive root.

## 5g. Stream-hash cross-validation (vicerpf)

For `lucia_ai_main_ac.awc` (5,887 streams): our `hash` column and the `NNN_<hash>` names from
`vicerpf convert` are **identical as sets (5,887/5,887)**, including the first five
(`00005696`, `00036228`, `00056f8c`, `00061c89`, `0007c8b9`). vicerpf's numeric file prefix is
not the stream index (its order is a permutation: its `100` is our stream 1000), so compare
by value, not by position. The manifest hash column is authoritative.
