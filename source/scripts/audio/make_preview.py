#!/usr/bin/env python3
"""Pick a few source/converted pairs for listening, longest first, into one preview folder.

Files are named `<bank>_<index>_src.wav` and `<bank>_<index>_mandy.wav` so they sort in pairs.

Usage:
    python -P make_preview.py --manifest work/audio/streams_lucia_vofx_final.csv \
        --converted work/converted/lucia --out work/preview [--count 10] [--min-seconds 0.8]
"""
import argparse
import csv
import os
import shutil
import sys
import wave


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--converted", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--min-seconds", type=float, default=0.8)
    args = ap.parse_args(argv)

    rows = [r for r in csv.DictReader(open(args.manifest, encoding="utf-8-sig")) if r.get("wav")]
    rows.sort(key=lambda r: -float(r.get("seconds") or 0))
    os.makedirs(args.out, exist_ok=True)

    made = 0
    for r in rows:
        if made >= args.count:
            break
        src = os.path.normpath(r["wav"])
        if not os.path.exists(src):
            continue
        with wave.open(src, "rb") as w:
            seconds = w.getnframes() / w.getframerate()
        if seconds < args.min_seconds:
            continue
        root = os.path.commonpath([os.path.dirname(os.path.dirname(src))])
        cand = os.path.join(args.converted, os.path.relpath(src, root))
        if not os.path.exists(cand):
            continue
        bank = os.path.basename(os.path.dirname(src))
        base = f"{bank}_{int(r['index']):03d}"
        shutil.copy2(src, os.path.join(args.out, base + "_src.wav"))
        shutil.copy2(cand, os.path.join(args.out, base + "_mandy.wav"))
        print(f"{base}: {seconds:.2f}s")
        made += 1

    print(f"{made} pairs -> {args.out}")
    return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
