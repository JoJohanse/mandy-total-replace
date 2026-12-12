#!/usr/bin/env python3
"""Build the mod-tree stream map for AWC banks: (position, stream word hash) from the bank header.

A mod file for stream N is named `<NNN>_<hash>.opus`; NNN is the stream's position in the AWC
header and <hash> its 29-bit stream word. Both come from the bank's own header, which this reads
through `vicerpf cat <game>/<mod_path>` and parses exactly as vicerpf's reader does:

  "ADAT", u32 flags, u32 streamCount, u32 end; skip one u32 if flags&0x400000, n u16 if 0x10000,
  u32 + n u32 if 0x200000; then n u32 words = hash (low 29 bits) | tagCount << 29.

The extraction manifest's `hash` column is name-derived for some banks; the header word is what
the game and the mod loader address, so it wins. Rows are matched by position (both sides walk the
header in order).

For rows without a `wav`, a path is derived from the extractor's layout:
  <wav-root>/<inner path after story000.rpf>/<bank stem>/sNNN.wav

Usage:
    python -P make_stream_map_vicerpf.py --manifest work/audio/streams_lucia_story.csv \
        --game E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK --out work/audio/story_final.csv \
        [--wav-root work/audio/wav/lucia_story] [--limit N]
"""
import argparse
import csv
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VICERPF = os.path.abspath(os.path.join(HERE, "..", "vicerpf", "vicerpf.exe"))


def stream_words(data):
    if data[:4] != b"ADAT":
        raise ValueError("not an AWC file")
    flags, n = struct.unpack_from("<II", data, 4)
    at = 0x10
    if flags & 0x40_0000:
        at += 4
    if flags & 0x1_0000:
        at += 2 * n
    if flags & 0x20_0000:
        at += 4 + 4 * n
    out = []
    for i in range(n):
        v = struct.unpack_from("<I", data, at + 4 * i)[0]
        out.append((v & 0x1FFF_FFFF, v >> 29))
    return out


def derive_wav(bank, index, wav_root):
    inner = bank.split("story000.rpf/", 1)[-1]
    parts = inner.split("/")
    parts[-1] = parts[-1][:-4] if parts[-1].lower().endswith(".awc") else parts[-1]
    return os.path.join(wav_root, *parts, f"s{index:03d}.wav")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--wav-root", default=None)
    ap.add_argument("--limit", type=int, default=0, help="banks, not rows")
    args = ap.parse_args(argv)

    rows = list(csv.DictReader(open(args.manifest, encoding="utf-8-sig")))
    exe = os.path.join(args.game, "game_scarlett_master.exe")

    banks = {}
    for r in rows:
        banks.setdefault(r.get("mod_path") or r["bank"], []).append(r)
    order = list(banks)
    if args.limit:
        order = order[: args.limit]

    bad = 0
    for n, key in enumerate(order, 1):
        target = os.path.join(args.game, *key.split("/"))
        print(f"[{n}/{len(order)}] {key}", flush=True)
        res = subprocess.run([VICERPF, "--exe", exe, "cat", target], capture_output=True)
        if res.returncode != 0 or not res.stdout:
            print("  cat failed:", (res.stderr or b"").decode("utf-8", "ignore").strip()[:300], flush=True)
            bad += 1
            continue
        try:
            words = stream_words(res.stdout)
        except (ValueError, struct.error) as e:
            print("  parse failed:", e, flush=True)
            bad += 1
            continue
        bank_rows = sorted(banks[key], key=lambda r: int(r["index"]))
        if len(words) != len(bank_rows):
            print(f"  count differs: {len(words)} header streams vs {len(bank_rows)} rows", flush=True)
            bad += 1
            continue
        for pos, (hsh, _tags), r in zip(range(len(words)), words, bank_rows):
            r["vpos"] = pos
            r["hash"] = f"{hsh:08x}"

    if args.wav_root:
        for r in rows:
            if not r.get("wav"):
                w = derive_wav(r["bank"], int(r["index"]), args.wav_root)
                r["wav"] = os.path.abspath(w) if os.path.exists(w) else ""

    fields = list(rows[0].keys())
    if "vpos" not in fields:
        fields.append("vpos")
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            r.setdefault("vpos", "")
            w.writerow(r)
    missing = sum(1 for r in rows if not r.get("vpos", ""))
    print(f"{len(rows)} rows -> {args.out}; {missing} without a position; "
          f"{sum(1 for r in rows if r.get('wav'))} with a WAV; {bad} banks failed")
    return 0 if missing == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
