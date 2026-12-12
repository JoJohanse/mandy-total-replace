#!/usr/bin/env python3
"""Export original + Mandy-converted WAV pairs for a list of Lucia dialogue lines.

Input: a TSV file with one line per row:
    <wave_or_substring>\t<description/text>
For each row, find the matching stream in the Lucia manifests (story + VOFX), then copy the
original source WAV and its converted counterpart into the output folder as:
    <NNN>_<wavename>_src.wav / <NNN>_<wavename>_mandy.wav
Also writes an A/B concatenated WAV (original then converted per line) and a text index.

Run: python -I export_prologue_ab.py --lines <tsv> --out <folder>
"""
import argparse
import csv
import os
import re
import shutil
import sys
import wave

MANIFESTS = [
    (r"E:/GAME/GTA6/mandy-totalReplace/work/audio/streams_lucia_story_final.csv",
     r"E:/GAME/GTA6/mandy-totalReplace/work/converted/lucia_story"),
    (r"E:/GAME/GTA6/mandy-totalReplace/work/audio/streams_lucia_vofx_final.csv",
     r"E:/GAME/GTA6/mandy-totalReplace/work/converted/lucia"),
]
SRC_ROOTS = [
    r"E:/GAME/GTA6/mandy-totalReplace/work/audio/wav/lucia_story",
    r"E:/GAME/GTA6/mandy-totalReplace/work/audio/wav/lucia",
]


def read_wav(path):
    with wave.open(path, "rb") as w:
        return w.getframerate(), w.getnchannels(), w.getsampwidth(), w.readframes(w.getnframes())


def write_wav(path, rate, ch, sw, frames):
    with wave.open(path, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(sw); w.setframerate(rate); w.writeframes(frames)


def find_pair(wave_name):
    """Return (src_path, converted_path, seconds, wave_name) for a wave name substring."""
    needle = wave_name.lower()
    for mf, conv in MANIFESTS:
        for r in csv.DictReader(open(mf, encoding="utf-8-sig")):
            w = r.get("wav") or ""
            bank = r.get("bank") or ""
            if not w:
                continue
            if needle in w.lower() or needle in bank.lower():
                src = os.path.normpath(w)
                if not os.path.exists(src):
                    continue
                conv_path = None
                for root in SRC_ROOTS:
                    try:
                        rel = os.path.relpath(src, root)
                    except ValueError:
                        continue
                    cand = os.path.normpath(os.path.join(conv, rel))
                    if os.path.exists(cand):
                        conv_path = cand
                        break
                if conv_path:
                    rate, ch, sw, frames = read_wav(src)
                    return src, conv_path, len(frames) / (rate * ch), os.path.basename(os.path.dirname(src))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", required=True, help="TSV: wave_name <TAB> description")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rows = []
    for line in open(args.lines, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        rows.append((parts[0].strip(), parts[1].strip() if len(parts) > 1 else ""))

    os.makedirs(args.out, exist_ok=True)
    index = []
    ab_src = []
    ab_conv = []
    made = 0
    for idx, (name, desc) in enumerate(rows, 1):
        found = find_pair(name)
        if not found:
            print(f"NOT FOUND: {name}")
            continue
        src, conv, seconds, folder = found
        base = f"{idx:02d}_{folder}_{name}"
        dst_src = os.path.join(args.out, base + "_ORIGINAL.wav")
        dst_conv = os.path.join(args.out, base + "_MANDY.wav")
        shutil.copy2(src, dst_src)
        shutil.copy2(conv, dst_conv)
        rate, ch, sw, frames = read_wav(src)
        ab_src.append((rate, ch, sw, frames))
        rate2, ch2, sw2, frames2 = read_wav(conv)
        ab_conv.append((rate2, ch2, sw2, frames2))
        index.append(f"{base}\t{name}\t{seconds:.2f}s\t{desc}\tORIGINAL={os.path.basename(dst_src)}\tMANDY={os.path.basename(dst_conv)}")
        print(f"{base}: {seconds:.2f}s  {desc}")
        made += 1

    if ab_src:
        rate, ch, sw = ab_src[0][0], ab_src[0][1], ab_src[0][2]
        write_wav(os.path.join(args.out, "PROLOGUE_AB.wav"), rate, ch, sw,
                  b"".join(f[3] for f in ab_src) + b"".join(f[3] for f in ab_conv))
        with open(os.path.join(args.out, "index.txt"), "w", encoding="utf-8") as f:
            f.write(f"{made} pairs. PROLOGUE_AB.wav order: all ORIGINAL lines, then all MANDY lines.\n\n")
            f.write("\n".join(index) + "\n")
    print(f"\n{made} pairs -> {args.out}")
    return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
