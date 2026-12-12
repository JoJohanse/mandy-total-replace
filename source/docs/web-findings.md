# GTA VI voice-replacement research (web + local build inspection)

Build under study: `GTA6.Xbox.v1.0.2.1-CYBERLEEK` (Xbox Series, RAGE 9, RPF9). Game version 1.0.2.1; public release 2026-11-19. Research date: 2026-12-12.

Confidence tags used below:

- **[CONFIRMED]** primary source, or directly observed in the local build.
- **[LIKELY]** consistent across two or more secondary sources, or strongly implied by tooling.
- **[SPECULATION]** inference, estimate, or unverified community claim.

Nothing here was written to the game files. Local inspection was read-only (header reads, signature scan, mmap search).

---

## 0. Executive summary (10 lines)

1. GTA VI still uses RAGE **AWC** audio containers plus **ADAT** music containers; the codec is overwhelmingly **Opus** (codec id `0x0B`), with small sets of **XMA2** (`0x05`), float PCM, and 16-bit PCM. It is not a brand-new audio codec.
2. RPF9 is real and matches the public spec exactly in this build: magic `9FPR`, encrypted AES-256-CBC TOC, RSA-2048 signature, names addressed by MurmurHash3-x64_128 (file names) and joaat (resources/audio). Audio stream ids are the low 29 bits of joaat(wave name).
3. `audio.rpf` is 28,543,454,672 bytes, 103 top-level pack entries, 7,160 banks, ~1.6M streams, ~1,300 hours. Local scan found nested `9FPR` packs at 0x2000/0x1294000/0x52bf000 and plaintext `ADAT` at 0x129b000, so the payload media is carveable even though the TOC is encrypted.
4. **Mandy exists and speaks.** She is a minor story NPC in Key Lento, voiced and mocapped by **Lexie Shoaibi**. Appears in Pipework, a second visit/confrontation around Home Sweet Home, an optional Lucia interaction, and texts. She is not radio/TV.
5. **There is no dedicated `mandy` voice bank.** The audio name DB has no Mandy bank; her roster/model entry is `cs_mandy` (hash `0x95460BFDB3907738`). By contrast Lucia has dedicated Opus banks: `sfx/Core.Speech.VOFX.rpf/lucia_01.awc`, `Lucia.awc`, `lucia_02..04`, `breathing_bankloaded_lucia_01` (~116 streams each, 48 kHz).
6. Verdict: **Mandy is cutscene/scripted-only. No clean dedicated bank. Clean-ish VO may exist only in per-scene cutscene channels (`c` / `ad`) or `speech.scripted` banks.** This is the single biggest constraint on the mod.
7. Tooling exists: **vicerpf** (MIT) decrypts RPF9 with keys read from your own exe, converts AWC to Ogg Opus, replaces **individual AWC streams** (`<entry>/<NNN_hash>.opus`), rebuilds, and installs through `vicerpf_mods.dll`. **SixNG** (GPL-3.0) maps subtitles to speakers/streams and exports audio. **forge9** (MIT) repacks whole entries. `rpf9-audio` (MIT) carves/decodes read-only.
8. Voice conversion: **Applio** (MIT, active 2026-12-11) is the best scriptable option: pinned torch 2.11.0, Python 3.12 env, cu128 wheels, `core.py` CLI for preprocess/extract/train/index and `batch_infer`. RVC official is the GUI fallback (py3.12 + torch 2.7.1+cu128). `rvc-python` and Seed-VC are stale/archived; avoid.
9. In-game audio replacement is **partially proven**: a rebuilt `audio.rpf` loaded, and the game read a replaced pause-menu music stream with no decoder error, but no audible confirmation (capture disabled). No public GTA VI voice-line replacement mod exists as of 2026-12-12; the Lucia->Mandy mod is a model swap only.
10. Recommended path: **SixNG to locate Mandy's lines -> Applio to train/convert -> ffmpeg to 48 kHz Ogg Opus -> vicerpf per-stream replace + modloader**. Expect 1-3 days of tooling work and one unverified audible-playback gate.

---

## 1. GTA VI / RAGE audio format

### 1.1 What the local build proves

| Observation | Value | Meaning |
|---|---|---|
| `audio.rpf` size | 28,543,454,672 bytes (28.5 GB) | matches the known VI audio archive |
| Magic at 0x00 | `9FPR` | RPF9, as documented |
| 0x04 | `0x00001350` (4944) | header + TOC + trailer size |
| 0x08 | `0x00000FB0` (4016) | TOC end |
| 0x0C | `0x00000DD0` (3536) | trailing block length |
| 0x10 | `0x2BF6A003EB8F299F` | 64-bit archive id |
| 0x18 | `0x7A00`, then `4` | section-A chunk count 4 |
| 0x1C | `0x150` | section-B size |
| 0x24 | `0x67` (103) | entry count = 103 packs |
| 0x2C | `0x01` | index width 1 byte |
| 0x2E | `0x09` | cipher descriptor 4 (`>>1`), A+B one CBC stream |
| Nested `9FPR` at | 0x2000 (18 entries), 0x1294000 (529), 0x52BF000 (46) | audio.rpf holds nested RPF9 packs |
| Plaintext `ADAT` at | 0x129B000 | media payload is carveable, not encrypted |
| `OggS` occurrences | sparse, mostly false positives in compressed data | Opus packets are not raw Ogg files in-place |

The header fields match the published RPF9 format write-up field-for-field (Kerosene/vicerpf, updated 2026-12-08): header 0x40 bytes, chunk directory, AES-256-CBC TOC, RSA-2048 signature, 64-bit MurmurHash3 name column, joaat column, location/cipher/chunk columns.

**Encryption split:** the TOC is encrypted (AES-256-CBC, key `0x10000001` + per-archive key/IV in chunk 1). The media is often plaintext: the Reddit datamine (2026-11-20) says the index was encrypted but the media was not, and local `ADAT` hits confirm it. Some entries do use a per-entry AES-256-CTR file cipher; vicerpf handles both.

### 1.2 Container and codec

**[CONFIRMED, two independent sources]**

- GTA VI keeps **AWC** (audio wave container) for sounds and **ADAT** for music/radio streams. ADAT is the GTA V `.awc` equivalent in this engine generation, but it is a distinct container used for music.
- AWC codec ids seen:
  - `0x0B` = **Opus**. Packets are copied as-is; 20 ms CELT fullband frames; 312 samples encoder delay; 48 kHz (some speech at 32.768 kHz; see below).
  - `0x05` = **XMA2**, 1,818 streams, mono, 32 kHz (Xbox format).
  - `0x00` = **16-bit PCM**, 19 streams (e.g. `vehicles.horns.awc`); 246 uncompressed sounds per the datamine across all archives.
  - `0x02` = not PCM; an impulse response (reverb) kept as frequency blocks (227 streams, `core.system.rpf`).
- Header changes from GTA V: with flag `0x10000`, a u16 per stream gives its first tag, followed by `(2n+1)` u32 and the tags; flag `0x400000` adds a u32 before them. Tags: `0x55` data, `0x76` format (32 bytes: samples, loop, rate 48000, headroom, codec, etc.), `0xA3` seek table, `0x36` peaks, `0xBD` markers. Music streams use `0x48` blocks instead of `0x76`.
- AWC is still a container of streams; each stream can be mono/stereo or a channel of a multichannel music bed. It is not one-file-per-line.

**Counts (two sources, slight scope differences):**

| Metric | Value | Source |
|---|---|---|
| Top-level packs | 103 | local header; Reddit |
| Banks/containers | 7,160 (SixNG) / 7,159 (Reddit) | SixNG; Reddit |
| Individual sounds/streams | 1.6M (SixNG) / 1,603,230 (Reddit) | SixNG; Reddit |
| Total duration | ~1,300 h (SixNG) / 1,582 h (Reddit) | SixNG; Reddit |
| 48 kHz Opus | 534,575 sounds, ~520 h, 16.9 GB | Reddit |
| Speech lines | 1,066,591 lines, ~1,062 h, ~5.6 kbit/s, 32 kHz, 4 GB in archive | Reddit |
| XMA2 | 1,818 streams, mono 32 kHz | SixNG / vicerpf |
| PCM | 19 (vicerpf) / 246 uncompressed (Reddit, all archives) | both |

**[LIKELY]** The 32 kHz speech lines are Opus in AWC at a non-48k sample-rate layout, not XMA2. Evidence: (a) SixNG says 99.7% of all streams are Opus and only 1,818 are XMA2; (b) vicerpf converts speech packs as Opus; (c) the datamine decoded 1.06M speech lines to FLAC, which is consistent with Opus packets at 32 kHz. The "32 kHz that a normal Opus file cannot play at the right speed" is a container sample-rate/layout quirk, not a different codec. The 1,818 XMA2 are a small subset, not the speech corpus.

**Naming/hashes:**

- File/entry names: 64-bit low half of **MurmurHash3 x64_128** (seed 0) of the lowercase name, plus a **joaat** column for 32-bit lookups.
- Audio bank container hash: `joaat("<pack>/<bank>")` lowercase, e.g. `core.resident/gun_pistol`.
- Audio stream id: **low 29 bits of joaat(wave name)**. Wave name is `<cue>_<take as two digits>`, e.g. `panic_communicate_01`.
- 874 banks store stream names in a name-tag chunk (type `0x5C`); SixNG recovers 409,881 of 414,570 streams in those banks, including 225,281 of 231,816 in the story pack.

### 1.3 Released extractors / repackers

| Tool | Repo | License | RPF9 support | Audio | Writes? |
|---|---|---|---|---|---|
| **vicerpf** | https://github.com/0x000NULL/vicerpf | MIT | Full: decrypt TOC/file data, list, extract, convert, replace, repack, mod loader | AWC -> Ogg Opus; per-stream replace | Yes, proven loading via modloader |
| **forge9** | https://github.com/nineforge0/forge9 | MIT | Decrypt TOC, list/search/extract/replace/repack, `--verify`, hash-guarded patches | Parses AWC/PSIN; whole-entry replace | Yes; repacked archives not yet shown loading in game per curated list |
| **SixNG** | https://github.com/holdmysocks/SixNG | GPL-3.0 | TOC read (Windows x64), extract, audio/subtitle mapping, models/textures | Audio banks, streams, subtitles, cutscene banks | No (extractor) |
| **rpf9-explorer** | https://github.com/breadbbbb/rpf9-explorer | No license file (source available) | Indexed/recovery modes, preview/export, staged replacements | Preview/export, no rebuild | No ("archive rebuilding remains unavailable") |
| **OpenVI** | https://github.com/TheoBIET/OpenVI | GPL-3.0 | Explorer/cataloger, carving | Audio preview | No |
| **OpenSix** | https://github.com/cyberpulse2077/OpenSix | Custom non-commercial | Prebuilt explorer, decrypts TOC | Audio/Bink preview, XMA2 | No |
| **Chomp** | https://github.com/dhannyell/chomp | Apache-2.0 | Explorer/extractor | Multitrack AWC, Bink 2 | Experimental texture patch only |
| **PercyStar** | https://github.com/rpatty-dev/PercyStar | NOASSERTION | Explorer | ADAT Opus, AWC player | No |
| **rpf9-audio** | https://github.com/jaylikesbunda/rpf9-audio | MIT | Carves `9FPR`, no TOC decrypt | AWC/ADAT -> WAV/Ogg Opus, no write | No |
| **AWC_from_RPF9_Extractor** | https://github.com/Albotterin/AWC_from_RPF9_Extractor | MIT | Carves RPF9 | ADAT music -> Ogg Opus; skips speech/XMA | No |
| **gta6-explorer** | per curated list | MIT | Read-only carving | AWC carving | No |
| **zeozeozeo/rpf9** | https://github.com/zeozeozeo/rpf9 | Unlicense | Library | none | Library |
| **RPFPackLib** | per curated list | MIT | C# library/CLI | none | Extract |

**OpenIV / CodeWalker:** no public RPF9 support found as of 2026-12-12. They remain GTA V/RDR2 tools. Do not expect them to open this build.

**Key legal/tooling norm:** nearly all TOC-decrypting tools read key material from the user's own `game_scarlett_master.exe` at runtime and ship no keys. That is the standard in this scene and the only workable route for named entries.

---

## 2. Voice replacement precedent and the audio-replace seam

### 2.1 GTA V precedent (how it is normally done)

**[CONFIRMED]**

- Voice lines live in `x64/audio/sfx/...` archives, e.g. `s_misc.rpf`, `pain.rpf`, `POLICE_SCANNER.rpf`, each containing `.awc` containers.
- `speech.dat` maps a speaker to speech entries: each entry has a **JOAAT name hash without the numbered variation suffix** (`FINDTHETIME_02` -> `FINDTHETIME`) and a variation count. Speaker entries map speaker hashes to blocks of speech entries. Misconfigured speaker data prevents lines playing.
- OpenIV edits AWC by exporting to openFormats (XML + WAV), editing, and importing. It cannot convert an arbitrary WAV/MP3 into a valid AWC because AWC needs metadata and can hold multiple tracks (OpenIV issue 357, 2016; still the model).
- Niko Bellic voice mod 2.2 (2020-2021) uses OIV packages replacing Michael/Franklin/Trevor; scripted events often keep original voices, and mouth sync can drift. This is whole-bank replacement, not per-line.
- AWCMaster (GPL-3.0, 2024) builds GTA V/FiveM AWCs from XML + CodeWalker.

### 2.2 GTA VI-specific voice mods as of 2026-12-12

**[CONFIRMED]**

- No public voice-line replacement mod exists. The widely covered **Lucia -> Mandy** mod is **VI-Patch** by ZiZc3: a model/face/body/outfit swap on jailbroken PS5 (GTA VI 01.002.001). Dialogue and mission objectives stay Lucia's. Tweaktown (2026-12-11) explicitly says the claim that AI recreated Lucia's lines in Mandy's voice is **unverified**, with no AI voice tool in the repo.
- Nexus does not host GTA VI voice mods (it hosts GTA V/other games). Viced.gg's GTA 6 audio page says **no PC build exists yet**; pages are reserved.
- AI "Lucia voice" websites exist (Fish Audio, getvoices.ai, anytospeech) but are TTS/voice changers, not game mods.

### 2.3 The documented seam in this build

**[CONFIRMED, local + docs]**

1. **Offline per-stream replacement (vicerpf).** This is the only documented path that can replace one voice line inside an AWC:
   - Convert: `vicerpf convert audio.rpf/sfx/<pack>.rpf -o out` -> one `.opus` per sound (folder for packs), Opus packets copied without decode/re-encode.
   - Replace: drop an Ogg Opus file named `<entry>.opus`, or `<entry>/<NNN_hash>.opus` for one sound of a pack. The hash is the stream id (low 29 bits of joaat(wave name)).
   - Constraints: Ogg Opus, mono or stereo as the original, 20 ms frames, libopus pre-skip 312. PCM sounds take `.wav`. Codec `0x05` (XMA2) and `0x02` are refused. Multichannel music takes one file per channel.
   - Install: `vicerpf mod install <game> <mod> --mods <folder>`; requires `vicerpf_mods.dll` in the mods folder. Without it the game stops on a rebuilt archive because the signature no longer matches.
   - Evidence: a rebuilt `audio.rpf` (28.5 GB) loaded under VIctory; the game read a replaced pause-menu music stream (33 requests, 16.8 MB of 64.3 MB) and logged no decoder error; tones were not heard because the audio capture build was unavailable. A replaced ordinary sound in another session was not requested by the game.
   - **Risk: audible playback of a replaced speech stream is not publicly confirmed.** The loader reads it; whether the speech event picks it up is the open gate.

2. **Whole-file/entry replacement (forge9 or vicerpf raw replace).** You can replace an entire `.awc` entry (all streams) and repack. forge9 re-encrypts the TOC and supports replace/repack; the curated list says repacked archives have not yet been shown loading in game. vicerpf's raw replace is proven for ordinary files/resources, less so for audio entries.

3. **Runtime plugin seam (VISE / ViceHook).**
   - **VISE** (VI Script Extender, MIT, v0.3.2, 2026-12-09) loads `.asi` plugins from `plugins/`, hot-reloadable Luau from `scripts/`, and has `vise-vfs.asi` file overrides in `mods/` and `mods/stream/` for `.meta/.xml/.ymt` and streaming assets "without repacking .rpf". Luau 0.3.2 can play `.wav` files.
   - **ViceHook** (MIT, 0.6.1, tested 2026-12-11) is a script hook/.asi loader/trainer for build 1.0.2.1. It exposes no audio or streaming hooks/natives; the only audio-adjacent feature is "next radio track".
   - Local `Larp/bin/winmm.dll` is a VISE proxy: strings `Swap Mod loaded by VISE as a plugin from a mods folder`, exports `vise_plugin_init`/`vise_plugin_shutdown`. `vodka-win64/mods/mandy-love.asi` exists. So runtime ASI/VISE is the local plugin seam, but **not a documented audio-replace API**.
   - No equivalent of the `shader-replace/` folder exists for audio in Larp/vodka; shader replacement is a graphics-only mechanism.

4. **VFS override (VISE).** Promising for loose files, but the docs only name metadata/streaming assets. Whether `audio.rpf` entries or `.awc` can be overridden through `mods/stream/` is **not documented** [SPECULATION/UNKNOWN].

**Conclusion:** the realistic seam is **offline per-stream AWC replacement via vicerpf + modloader**, with SixNG used to find the right stream. Runtime VISE playback is useful for custom radio/ambience, not for replacing lip-synced story dialogue.

---

## 3. Character facts

### 3.1 Mandy

**[CONFIRMED]**

- **Who:** Mandy is a minor story character in GTA VI, one of Brian Heder's tenants in Key Lento, Leonida Keys. She has an obsessive romantic interest in Jason Duval. She is flirtatious, manipulative, and implied to be dangerous (a decomposing finger in her sink, battery acid, a dirt pile).
- **Voice/mocap:** **Lexie Shoaibi**; she confirmed on Instagram that she does both voice-over and motion capture (VICE, 2026-11-19). GTA Wiki cites the Instagram post and the VICE article.
- **Scenes:** Pipework (Chapter 1, mission 7; Jason collects rent, fixes the sink, finds a finger; she makes a pass and is rejected), a second visit/confrontation around Home Sweet Home (she tells police she wanted to burn Jason's house down; Jason overhears/confronts her), an optional Lucia interaction where Lucia warns her away from Jason, plus hostile text messages. Roughly **3-5 scenes**, likely **under 10 minutes of total unique dialogue** [ESTIMATE].
- **Not radio/TV:** no evidence of a radio or TV role. She is a story NPC.
- **Surname:** "Russell" is widely circulated but **not officially confirmed**; GTA Wiki says there is no official proof and it may be fan fiction. The wiki image file is `Mandy_Russell.png`, but that is not proof.
- **Model/roster:** `cs_mandy`, model hash `0x95460BFDB3907738` (UnknownCheats model list; SixNG maps display name "Mandy" to `cs_mandy`). Some rosters label the asset "Mandy Love".

### 3.2 Lucia

**[CONFIRMED]**

- **Voice actor:** **Manni L. Perez**; she won Best Performance at The Game Awards 2026 for Lucia Caminos (Wikipedia, IMDb, Polygon, Today).
- **Model:** `player_story000_00`; cutscene head `cs_lucia`; the game's character table maps `cs_lucia` to the one model named "lucia".
- **Voice assets (coordinator's local extraction, 2026-12-12):** dedicated banks under `sfx/Core.Speech.VOFX.rpf/`:
  - `lucia_01.awc`
  - `Lucia.awc`
  - `lucia_02.awc` .. `lucia_04.awc`
  - `breathing_bankloaded_lucia_01`
  - Opus 48 kHz, ~116 streams each.
- **Layout:** the story pack's speech file (schema 18) has one object per voice, named like the character (`jason`, `lucia`). Generic speech (a wave each character voice records) sits in several banks, one per voice; the voice object lists each speech context and the container of the bank holding its takes.
- **Cutscene banks:** a cutscene bank's streams are `joaat("<scene>.<channel>") & 0x1FFFFFFF` for channels `c`, `l`, `r`, `ad`, `ls`, `rs`, `music.l`, `music.r`. 1,942 of 2,824 scenes get a bank (443 banks), each with `c/l/r/ad` and some with `ls/rs` and the music pair.

### 3.3 Mandy voice availability (the decision point)

**One-line verdict: CUTSCENE/SCRIPTED-ONLY. No dedicated Mandy bank; clean-ish VO exists only as per-scene cutscene channel audio or `speech.scripted` mission lines. No standalone promo audio confirmed.**

**1) Who is Mandy, and does she speak?**

Mandy is a minor story NPC, not radio/TV. She has speaking lines: Lexie Shoaibi confirmed she did the voice-over, and the scenes above contain dialogue. She appears in roughly 3-5 scenes/missions (Pipework, second visit/confrontation, optional Lucia interaction, texts), likely under 10 minutes of unique lines. Sources: GTA Wiki (updated 2026-12-06), VICE (2026-11-19), Rare Thief Pipework walkthrough (2026-11-18), Keengamer/YouTube "All Mandy Scenes".

**2) Is `cs_mandy` cutscene-only?**

**[LIKELY]** Yes, in the GTA V sense. `cs_*` is the cutscene-model prefix; the audio name DB has no `mandy` bank; the only dedicated per-character banks found are Lucia's `speech.player`/VOFX banks. GTA VI's layout is a hybrid that matches GTA V's concept:
- **Per-scene cutscene banks** for cinematic VO (group `cutscene`, 5,502 entries in the story pack; bank keyed by scene name + channel `c/l/r/ad`).
- **Per-character generic speech banks** for free-roam/repeatable lines (`speech.player`; e.g. Lucia's VOFX banks).
- **Mission/scripted speech** in `speech.scripted` (59,623 entries in the story pack), which is where a one-off mission NPC like Mandy most plausibly lives.
- 704 `core.speech.ped` voice banks remain unnamed; one could be Mandy's generic ped voice, but there is no name evidence and no VOFX bank. Absence of a name is not absolute proof (name coverage is 95.5%, 98.3% with OpenVI-CE), but combined with `cs_mandy` it is strong.

So: treat Mandy as **cutscene/scripted-only**; do not expect a clean per-character bank.

**3) Bink Audio export from `.bk2`, and is VO mixed?**

**[CONFIRMED tooling]**

- `movies.rpf` holds 515 Bink 2 files, 8.83 GB, ~236 minutes, 30 fps; 196 have audio (48 kHz); 29 have more than one track (SixNG, Reddit).
- **codingkoala/bink2-decoder** (Apache-2.0) is a clean-room Rust decoder. CLI examples:
  - `cargo run --release --example bk2dump -- in.bk2 out.y4m [max_frames]`
  - `cargo run --release --example bk2wav -- in.bk2 out.wav [track]`
  - Audio supports Bink Audio DCT, mono/stereo, versions 1 and 2; RDFT not supported. It says it is tested on synthetic streams, not real files, so validate on a sample.
- **jaylikesbunda/bink2vid** (MIT) is the practical Windows extractor: `bink2vid audio movie.bk2 movie.wav --track 0`. It needs a user-supplied x64 `bink2w64.dll` from a game you own (2020+ build for `KB2n`) and FFmpeg >= 9.1. It also has `rpf scan|carve movies.rpf` to carve `.bk2` without keys.
- **SixNG**: `sixng movies movies --out <dir> --extract` carves all 515 BK2 files and writes `movies.json` with offsets, sizes, resolutions, frames, duration, keyframes and audio tracks.

**Mixed or separate?** Two different things:
- The **BK2 program audio** is a normal Bink Audio track: typically a mixed presentation (dialogue + music + SFX), with multiple tracks usually being languages, not stems. `bink2vid audio --track N` extracts one mixed track.
- The **game's cutscene audio banks** are separate and channelized: `c` (center/dialogue), `l`/`r` (left/right), `ad` (audio description), `ls`/`rs`, `music.l`/`music.r`. The `c` channel is the best candidate for clean dialogue, and `ad` is narration. **Prefer the AWC cutscene bank over BK2 audio** for VO.

**4) Cutscene audio bank naming a modder can target**

**[CONFIRMED]**

- Bank stream id: `joaat("<scene>.<channel>") & 0x1FFFFFFF`, channels `c`, `l`, `r`, `ad`, `ls`, `rs`, `music.l`, `music.r`. Example: `air_tail_int.c` = `0x106B5E4B`.
- Scene name is the scene's own name, or the name without `_pN`/`_tNN`/`_xN`, or the audio name in the scene file (`<mission>_<scene>`).
- Story pack groups: `cutscene` (5,502), `speech.scripted` (59,623), `speech.player`, `script`, `streams`, plus three small speech groups.
- Per-mission **conversation files** (~730 in the story pack) list characters and lines in order. Each line stores the subtitle label in plain text, the audio cue (`Context`), and the take (`Variation`). The wave is `<cue>_<take as two digits>`; its joaat low 29 bits is the stream id. The speaker's voice bank is chosen from the speech file's per-voice object.
- Tool: `sixng dialogue-links --conversations 'pack/story000/story000' --text-table text-export/text/data/<table>.json` writes `dialogue_links.json` linking subtitle -> speaker -> bank/stream. Then `sixng text --find` and the Audio/Scenes tabs show speaker and line.

**Practical targeting recipe for Mandy:**
1. `sixng text data --out text-export` (decodes 14,482 tables / 4.21M strings).
2. `sixng audio audio` and `sixng audio pack/story000/story000` (build audio indexes; ~2.5 min for audio.rpf).
3. `sixng dialogue-links --conversations 'pack/story000/story000' --text-table text-export/text/data/<table>.json`.
4. Filter `dialogue_links.json` for speaker hash `joaat("mandy") = 0x03A885E6` (candidate; verify; if the speaker string is `mandy_russell` the hash differs) or speaker display "Mandy".
5. For each hit, note bank offset + stream id + wave name. If it resolves to a `cutscene` bank, target the `c` stream. If it resolves to `speech.scripted`, target that bank/stream.
6. Export the stream to WAV, transcribe/audition to confirm it is Mandy, then use as source/target.

**5) Fallback reference voice if no clean Mandy audio exists**

- **No confirmed official solo Mandy promo audio.** She was not a trailer narrator; the trailers/promo do not provide a clean isolated Mandy monologue (no evidence found). Do not assume trailer audio is clean; it is mixed with music.
- Best fallback order:
  1. Cutscene `c` channel (center) + UVR/RoFormer separation; this is likely the cleanest in-game source.
  2. `speech.scripted` mission lines (dry VO banks, likely clean) if her lines are there.
  3. **Lexie Shoaibi's public interviews/streams** (e.g. the Hasan Piker stream, Instagram videos) as a reference for her natural voice. This is the actor, not the Mandy performance, and requires consent and rights clearance.
  4. A soundalike voice actor, recorded clean, with consent.
- Do not use a random AI "Mandy" model from a voice marketplace; provenance and consent are unclear.

**Feasibility:** Mandy likely has **under 10 minutes** of unique clean speech, below RVC's recommended 10-minute minimum and far below the 30-60 minutes for a robust model. A clone is possible but will be weak/identity-limited. Options: (a) train on all Mandy lines plus actor interview audio with consent; (b) use a zero-shot converter (Seed-VC, archived but usable) with a 10-30 s reference; (c) use a soundalike actor for new lines. The mod's "total replace" ambition is more feasible if the target voice is a different, data-rich speaker (e.g. Lucia), not Mandy.

---

## 4. Voice conversion toolchain (2026, Windows, RTX 5070 12 GB)

### 4.1 Recommendation

**Use Applio, in a Python 3.12 conda env, with its `core.py` CLI.** It is the only actively maintained RVC-lineage tool with first-class batch CLI, current torch, and a permissive license.

Why not the others:

| Option | Status | Why not |
|---|---|---|
| **Applio** | Active (pushed 2026-12-11), MIT, 4.1k stars | **Recommended.** Pins torch 2.11.0, numpy 2.4.6, transformers 5.13.1; CLI for preprocess/extract/train/index/batch_infer; Windows installer creates Python 3.12 env. |
| **RVC-Project WebUI** | Active (pushed 2026-08-04), MIT, 39.5k stars | Good GUI fallback. Requires Python 3.12 + torch 2.7.1+cu128 via a special requirements file; no batch CLI, Gradio 3.14. RTX 50 needs the cu128 pair; the old nightly-hack issue is still the community path. |
| **rvc-python** | 0.1.5, Nov 2024, MIT | Pins torch 2.1.1+cu118, no Blackwell/sm_120. Unmaintained. Avoid. |
| **Seed-VC** | Archived Apr 2025, GPL-3.0 | Zero-shot, no training needed, but archived and diffusion-based; useful only as a quick reference test. |
| **so-vits-svc** | Archived 2023, AGPL-3.0 | Obsolete. |
| **GPT-SoVITS** | Active Nov 2026, MIT | TTS/voice cloning, not conversion of existing dialogue; needs transcripts/alignment. Higher effort for this task. |

### 4.2 Exact install (Applio, scriptable)

**Option A - bundled installer (simplest):**

```bat
git clone https://github.com/IAHispano/Applio
cd Applio
run-install.bat
run-applio.bat
```

`run-install.bat` downloads Miniconda3 py312, creates `./env` with `python=3.12`, and runs:
`uv pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match`.

**Option B - your own conda env (recommended for scripting):**

```bat
conda create -n applio python=3.12 -y
conda activate applio
git clone https://github.com/IAHispano/Applio
cd Applio
python -m pip install uv
uv pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
python core.py prerequisites
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0))"
```

Expected: torch 2.11.0, CUDA 12.x runtime bundled by the wheel, device `NVIDIA GeForce RTX 5070`. `cu128` wheels support Blackwell sm_120; you do **not** need a separate CUDA 13 toolkit install.

**Python constraints:** Applio's tested env is 3.12. Python 3.13 may work with torch 2.11, but several pinned wheels and the installer assume 3.12; use conda 3.12 rather than fight it. Do not use the system 3.13 for Applio.

**Pretrained models (auto-downloaded by `core.py prerequisites`):**

- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/predictors/rmvpe.pt`
- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/predictors/fcpe.pt`
- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/predictors/swift.onnx`
- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/embedders/contentvec/pytorch_model.bin`
- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/embedders/contentvec/config.json`
- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/pretrained_v2/f0G40k.pth`
- `https://huggingface.co/IAHispano/Applio/resolve/main/Resources/pretrained_v2/f0D40k.pth`
- (also f0G/D 32k and 48k; RefineGAN 24k/32k)

`core.py prerequisites` downloads HiFi-GAN/RefineGAN, predictors, ContentVec, and ffmpeg/ffprobe into the right folders.

### 4.3 Training commands (10-60 min clean speech)

```bat
python core.py preprocess --model_name MandySrc --dataset_path assets/datasets/MandySrc --sample_rate 40000 --cut_preprocess Automatic --noise_reduction --noise_reduction_strength 0.7
python core.py extract --model_name MandySrc --sample_rate 40000 --f0_method rmvpe --embedder_model contentvec --gpu 0
python core.py train --model_name MandySrc --sample_rate 40000 --batch_size 8 --save_every_epoch 25 --total_epoch 300 --gpu 0
python core.py index --model_name MandySrc
```

Notes:

- 40k is the standard RVC v2 target; 48k is also available if the source is clean 48k. Use the same sample rate for preprocess, extract, train, index.
- `--batch_size 8` is safe on 12 GB; 12-16 is possible at 40k if VRAM allows. If OOM, reduce to 4-6.
- 200-300 epochs is the usual range for 10-30 min clean data. 300 is a stopping target, not a guarantee; compare held-out conversions at checkpoints.
- `--f0_method rmvpe` is the best general pitch extractor; `fcpe` is faster.
- `--embedder_model contentvec` is the default; use the same at inference.

### 4.4 Batch conversion

```bat
python core.py batch_infer --input_folder work/wav/mandy_in --output_folder work/wav/mandy_out --pth_path logs/MandySrc/MandySrc.pth --index_path logs/MandySrc/MandySrc.index --f0_method rmvpe --pitch 0 --index_rate 0.75 --protect 0.33 --export_format WAV
```

Use the exported inference `.pth` (not a `G_*.pth` training checkpoint) and its matching `.index`. `--index_rate 0.75` is a good start for identity; lower it if artifacts; `--protect 0.33` preserves consonants/breaths. For male->female or female->male, set `--pitch` +/- semitones (try +/-4-8).

### 4.5 VRAM and time expectations (RTX 5070 12 GB)

| Stage | VRAM | Time |
|---|---|---|
| Preprocess/extract (10-60 min data) | 2-4 GB | 2-10 min |
| Train 40k, batch 8, 200-300 epochs, 10-30 min data | 6-9 GB | ~20-90 min (estimate) |
| Train with 60 min data | 8-11 GB | ~1.5-4 h (estimate) |
| Batch inference | 2-4 GB | ~5-15x faster than realtime per file (estimate) |

These are estimates; actual time depends on epoch count, data length, and GPU clocks. A 12 GB card is comfortably above the 6-8 GB floor for RVC v2.

### 4.6 Licenses and ethics

- Applio: MIT code and weights; official version also subject to its Terms of Use. Commercial use permitted under those terms.
- RVC-Project: MIT.
- ContentVec embedder: MIT (per its repo); RMVPE model license is not clearly stated in the Applio bundle; treat as research-use and credit.
- Seed-VC: GPL-3.0 (archived).
- `rvc-python`: MIT.
- Voice cloning: get **explicit consent** from the voice actor/rightsholder, especially for a commercial game character. Do not clone Lexie Shoaibi or Manni L. Perez without permission. Do not distribute game audio or a model trained on it. Rockstar/Take-Two EULA and DMCA risk apply.

---

## 5. Practical audio pipeline

### 5.1 Preferred: raw speech banks, not cutscenes

**[CONFIRMED]**

- `audio.rpf` contains 1.06M speech lines at ~5.6 kbit/s, 32 kHz, ~4 GB in-archive. These are dry VO lines (not mixed with music), which is ideal for training, but the bitrate is very low. They are Opus in AWC, not XMA2.
- SixNG's `dialogue_links.json` maps subtitle -> speaker -> bank/stream, so you can extract **only Mandy's lines** instead of all 1.06M.
- Prefer this over cutscene rips for dataset quality and volume. Downside: 5.6 kbit/s codec artifacts; denoise/de-reverb may help but cannot restore detail.

### 5.2 Cutscene extraction (fallback or extra data)

1. Carve movies: `sixng movies movies --out work/movies --extract` (515 BK2, 8.83 GB) or `bink2vid rpf carve movies.rpf`.
2. Extract audio: `bink2vid audio movie.bk2 movie.wav --track 0` (needs `bink2w64.dll` + FFmpeg >= 9.1), or `bk2wav in.bk2 out.wav [track]`.
3. Check channel count with `ffprobe`. If 5.1:
   - Center-only (dialogue): `ffmpeg -i in.wav -af "pan=mono|c0=FC" -ar 48000 -c:a pcm_s24le center.wav`
   - Stereo downmix: `ffmpeg -i in.wav -af "pan=stereo|c0=0.5*FL+0.707*FC+0.5*SL|c1=0.5*FR+0.707*FC+0.5*SR" -ar 48000 -c:a pcm_s24le downmix.wav`
4. Source separation if music/SFX remain:
   `audio-separator center.wav --model_filename model_bs_roformer_ep_317_sdr_12.9755.ckpt --output_format WAV --output_dir out`
   or for long files `--chunk_duration 600`.
5. De-reverb/de-echo: UVR DeEcho-DeReverb model, then light noise reduction (Applio `--clean_audio` or RX/iZotope if available).
6. Resample to 40k mono for RVC: `ffmpeg -i clean.wav -ar 40000 -ac 1 -c:a pcm_s16le train.wav`.

**Caveat:** BK2 audio is a mixed presentation; the `c` channel of the AWC cutscene bank is better. If you must use BK2, center extraction only helps if the mix is true 5.1 with dialogue in center; many game mixes are stereo, in which case separation is the only option.

### 5.3 Source separation tool

**[CONFIRMED]**

- `python-audio-separator` 0.49.1 (2026-12-01), MIT, Python >= 3.10 (3.14.1 excluded). Supports MDX, VR Arch, Demucs, MDXC/RoFormer; 2/4/6 stems; batch directories; `--chunk_duration` for long files; default FLAC, `--output_format WAV`.
- Install: `pip install "audio-separator[gpu]"`.
- Dialogue vs music: BS-RoFormer (`model_bs_roformer_ep_317_sdr_12.9755.ckpt`) or MDX23C are the strongest vocal separators; Demucs v4 is a good fallback. 12 GB VRAM is ample; use chunking for >1 h.
- UVR5 GUI (Anjok07) is the GUI equivalent; audio-separator is better for batch/scripting.

### 5.4 Re-encoding for GTA VI AWC

**[CONFIRMED]**

vicerpf wants Ogg Opus, mono/stereo as the original, 20 ms frames, libopus pre-skip 312:

```bat
ffmpeg -i converted.wav -ar 48000 -ac 1 -c:a libopus -b:a 64k -frame_duration 20 -application audio out.opus
```

- 64k is a reasonable match for speech; the original speech is ~5.6 kbit/s, so a higher bitrate is not harmful but wastes space.
- Keep the original channel count (mono for speech lines, stereo if the source was stereo).
- If replacing a 32 kHz speech sound, test one stream first; vicerpf writes the header's sample rate from the file. Do not batch-replace 1,000 streams before verifying playback.

---

## 6. Recommended path (ranked by effort/risk)

### Option 1 (recommended): SixNG locate -> Applio convert -> vicerpf per-stream replace

**Effort:** 1-3 days of tooling; **Risk:** medium (one unverified audible gate).

1. Build the audio index and dialogue links with SixNG.
2. Identify Mandy's speaker hash/scenes and export her source lines (and/or Lucia's clean bank if the target is Lucia).
3. Train an Applio model on the **target** voice (10-60 min clean).
4. Batch-convert the source lines.
5. Re-encode to Ogg Opus 48k mono/stereo, 20 ms.
6. Replace per stream with vicerpf (`<entry>/<NNN_hash>.opus`), `mod install` into the mods folder with `vicerpf_mods.dll`.
7. Launch under larp/vodka and verify one line audibly before scaling.

**Why first:** the only path that can replace individual voice lines while preserving the rest of the AWC; proven archive loading; tooling is open source and current.

**Kill criteria:** if the game does not audibly play the replaced speech stream (only reads it), fall back to whole-bank replacement or a runtime hook.

### Option 2: Whole-AWC replacement (forge9/vicerpf raw)

**Effort:** hours; **Risk:** medium-high.

Replace the entire `.awc` with a rebuilt one containing all replacement lines. Simpler mapping, but you must rebuild every stream and match durations; forge9 repacks are not yet shown loading in game. Use only if per-stream replacement fails.

### Option 3: Runtime VISE plugin playback

**Effort:** days; **Risk:** high.

Use VISE `.asi`/Luau `.wav` playback to trigger custom audio on events. No documented speech-event hook, no lip sync, and ViceHook exposes no audio natives. Suitable for custom radio/ambience, not story dialogue.

### Option 4: Cutscene-only dub via BK2 re-encode

**Effort:** high; **Risk:** high.

Replace the Bink video's audio track and re-encode the movie. Only affects cutscenes, not gameplay VO; Bink encoding is proprietary and the game may reject modified movies. Not recommended.

### Option 5: Wait for official PC build/tools

**Effort:** zero now; **Risk:** low but delays.

Viced.gg says no PC build exists yet. Official PC release will bring OpenIV/CodeWalker-class tools and likely a much easier audio pipeline. If the mod is not time-critical, this is the lowest-risk long-term path.

---

## 7. Concrete URLs to download

### Format/tooling

- RPF9 format spec (Kerosene, 2026-12-08): https://kerosene.gg/research/formats/rpf9
- vicerpf (MIT): https://github.com/0x000NULL/vicerpf
- ViceHook (MIT): https://github.com/0x000NULL/vicehook
- forge9 (MIT): https://github.com/nineforge0/forge9
- SixNG (GPL-3.0): https://github.com/holdmysocks/SixNG
- rpf9-explorer: https://github.com/breadbbbb/rpf9-explorer
- rpf9-audio (MIT): https://github.com/jaylikesbunda/rpf9-audio
- AWC_from_RPF9_Extractor (MIT): https://github.com/Albotterin/AWC_from_RPF9_Extractor
- OpenVI (GPL-3.0): https://github.com/TheoBIET/OpenVI
- OpenSix: https://github.com/cyberpulse2077/OpenSix
- Chomp (Apache-2.0): https://github.com/dhannyell/chomp
- PercyStar: https://github.com/rpatty-dev/PercyStar
- Curated list: https://github.com/Ahmet-Dedeler/awesome-gta6-reverse-engineering
- VISE (MIT): https://github.com/letilav0/VISE (LibertyCity mirror: https://libertycity.net/files/gta-6/249494-vise-mod-loader-luau-scripts-and-built.html)

### Voice conversion

- Applio (MIT): https://github.com/IAHispano/Applio
- Applio CLI docs: https://docs.applio.org/reference/cli
- Applio training docs: https://docs.applio.org/getting-started/training
- Applio pretrained root: https://huggingface.co/IAHispano/Applio/resolve/main/Resources/
- RMVPE: https://huggingface.co/IAHispano/Applio/resolve/main/Resources/predictors/rmvpe.pt
- ContentVec: https://huggingface.co/IAHispano/Applio/resolve/main/Resources/embedders/contentvec/pytorch_model.bin
- RVC WebUI (MIT): https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI
- RVC cu128/py312 requirements: https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/blob/main/requirments_cu128_py312.txt
- PyTorch cu128 wheels: https://download.pytorch.org/whl/cu128
- rvc-python (avoid): https://github.com/daswer123/rvc-python
- Seed-VC (archived): https://github.com/Plachtaa/seed-vc

### Separation / video

- audio-separator (MIT): https://github.com/nomadkaraoke/python-audio-separator
- UVR5 GUI: https://github.com/Anjok07/ultimatevocalremovergui
- bink2-decoder (Apache-2.0): https://github.com/codingkoala/bink2-decoder
- bink2vid (MIT): https://github.com/jaylikesbunda/bink2vid
- FFmpeg: https://ffmpeg.org/download.html
- FFmpeg pan filter docs: https://ffmpeg.org/ffmpeg-filters.html#pan

### Character sources

- GTA Wiki Mandy: https://gta.fandom.com/wiki/Mandy_(Grand_Theft_Auto_VI)
- VICE Mandy actor article (2026-11-19): https://www.vice.com/en/article/gta-6-mandy-actor-lexie-shoaibi
- Rare Thief Pipework walkthrough: https://rarethief.com/gta-vi-pipework-walkthrough
- Wikipedia Manni L. Perez: https://en.wikipedia.org/wiki/Manni_L._Perez
- IMDb Manni L. Perez: https://www.imdb.com/name/nm9168780
- Tweaktown Lucia->Mandy model swap (2026-12-11): https://www.tweaktown.com/news/115232/gta-6-mod-swaps-lucia-for-mandy-making-it-possible-to-completely-remove-lucia/index.html
- Reddit audio/movie datamine (2026-11-20): https://www.reddit.com/r/GTA6unmoderated/comments/1y0w9kx/the_grand_theft_auto_six_xbox_build_leak_is_100/
- UnknownCheats model hash list: https://www.unknowncheats.me/forum/grand-theft-auto-vi/782733-gta-vi-reversal-structs-offsets-5.html
- Viced.gg "no PC build yet": https://viced.gg/mods/audio

---

## 8. Open questions / risks

1. **Audible playback of replaced speech is unverified.** The archive is read, but no public report confirms a replaced voice line is heard. Test one line before scaling. This is the go/no-go gate.
2. **No dedicated Mandy bank.** The name DB absence may be a coverage gap, but `cs_mandy` + no VOFX bank + the scene list makes cutscene-only the working assumption. Confirm with SixNG `dialogue-links` output for speaker `mandy` (candidate hash `0x03A885E6`) before building the dataset.
3. **Speech bitrate is low (5.6 kbit/s, 32 kHz).** Training on it will produce artifacts. Cutscene `c` channel may be better but mixed; source separation cannot recover missing detail.
4. **Mandy's total unique speech is likely <10 min.** A robust RVC model needs 10-60 min; expect a weak clone, or use zero-shot/soundalike. The mod may be more viable if the target is a data-rich voice (e.g. Lucia).
5. **vicerpf/forge9 are one-build tools.** Tested on Xbox Series 1.0.2.1, not PS5. A game update can break names/offsets; rebuild indexes after updates.
6. **Modloader bypasses the RPF9 signature check in memory.** Online use risks bans; keep offline. Take-Two has issued DMCA takedowns for GTA VI reverse-engineering projects (Leonida, VIctory, xcl, mandy runtime, etc.). Do not redistribute game assets or keys.
7. **Legal/consent.** Voice cloning a real actor without consent is risky and may be unlawful in some jurisdictions. Get permission; do not ship a model trained on copyrighted game audio.
8. **`cs_mandy` may be used in scripted gameplay, not only cutscenes.** The prefix and bank absence point to cutscene-only, but Pipework is playable. Treat `speech.scripted` as the second likely location and check both.

---

## 9. Source notes (dates/versions)

- Kerosene RPF9 format write-up: updated 2026-12-08, built against Xbox Series 1.0.2.1; documents header, chunks, AES-256-CBC TOC, RSA-2048 signature, columns, AWC/ADAT, writing, limits.
- vicerpf README/REFERENCE: MIT; tested on Xbox Series 1.0.2.1; AWC -> Ogg Opus; per-stream `.opus` replacement; modloader; `%LOCALAPPDATA%/victory/mods` or `VICTORY_HOME`.
- SixNG README: GPL-3.0, pushed 2026-12-10; audio index 7,160 banks/1.6M streams; dialogue links; cutscene banks; text tables.
- Reddit datamine: 2026-11-20; 103 packs, 1.6M sounds, 1,582 h, 1.06M speech lines, 515 BK2/8.8 GB.
- GTA Wiki Mandy: last edited 2026-12-06; VICE reference 2026-11-19.
- VICE: 2026-11-19; Lexie Shoaibi confirms voice + mocap.
- Tweaktown: 2026-12-11; VI-Patch model swap; AI voice claim unverified.
- Applio: pushed 2026-12-11; torch 2.11.0, numpy 2.4.6, transformers 5.13.1, cu128 installer, Python 3.12.
- RVC-Project: pushed 2026-08-04; Python 3.12 + torch 2.7.1+cu128 requirements file.
- rvc-python: 0.1.5, 2024-11-04; torch 2.1.1+cu118.
- Seed-VC: archived 2025-04-20.
- so-vits-svc: archived 2023-11-11.
- audio-separator: 0.49.1, 2026-12-01; Python >=3.10, 3.14.1 excluded; MIT.
- bink2-decoder: Apache-2.0; audio DCT mono/stereo, synthetic tests only.
- bink2vid: MIT; needs user-supplied bink2w64.dll + FFmpeg >=9.1.
- VISE: v0.3.2, 2026-12-09; MIT; plugins/scripts/VFS; Luau `.wav` playback.
- ViceHook: 0.6.1, tested 2026-12-11; MIT; no audio hooks.
