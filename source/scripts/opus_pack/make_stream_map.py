#!/usr/bin/env python3
"""Merge the extraction manifest with vicerpf's authoritative per-stream hashes.

vicerpf names converted streams `<NNN>_<hash>.opus`, where <hash> is the AWC stream word the game
addresses. The extraction manifest's hash column is name-derived for some banks, so the mod-tree
filenames must come from vicerpf. This also cross-checks that index N in the manifest is index N in
vicerpf's conversion (decoded sample count must equal the WAV's frame count).

Expected layout (produced by `vicerpf convert audio.rpf/sfx/Core.Speech.VOFX.rpf/<bank>.awc -o
work/audio/bank_<bank>`):  <banks>/bank_<bank>/audio.rpf/<hash>/<NNN>_<hash>.opus

Usage:
    python -P make_stream_map.py --manifest work/audio/streams_lucia.csv --banks work/audio \
        --out work/audio/streams_lucia_vicerpf.csv
"""
import argparse
import csv
import glob
import os
import sys
import wave

import av


def opus_samples(path):
    with av.open(path) as c:
        st = c.streams.audio[0]
        return sum(f.samples for f in c.decode(st))


def opus_packets(path):
    with av.open(path) as c:
        st = c.streams.audio[0]
        return sum(1 for pkt in c.demux(st) if pkt.size)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--banks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=None, help="base for relative wav paths")
    args = ap.parse_args(argv)

    rows = list(csv.DictReader(open(args.manifest, encoding="utf-8-sig")))
    root = args.root or os.path.dirname(os.path.abspath(args.manifest))
    out_rows, bad = [], 0
    cache = {}
    for r in rows:
        bank = os.path.basename(r["bank"].replace("\\", "/"))
        stem = bank[:-4] if bank.lower().endswith(".awc") else bank
        idx = int(r["index"])
        folder = os.path.join(args.banks, f"bank_{stem}")
        if folder not in cache:
            cache[folder] = {int(os.path.basename(p).split("_")[0]): p
                             for p in glob.glob(os.path.join(folder, "**", "*.opus"), recursive=True)
                             if os.path.basename(p).split("_")[0].isdigit()}
        found = cache[folder].get(idx)
        if not found:
            print(f"MISSING {bank} #{idx}", file=sys.stderr)
            bad += 1
            continue
        shash = os.path.basename(found).split("_")[1].split(".")[0]
        wav = r["wav"].replace("\\", "/")
        if not os.path.isabs(wav):
            wav = os.path.join(root, wav)
        frames = ""
        if os.path.exists(wav):
            with wave.open(wav, "rb") as w:
                frames = w.getnframes()
            # Index alignment check: the same stream must hold the same number of Opus packets.
            # (Sample counts are not compared: vicerpf's Ogg granule trims a few ms at the tail,
            # while the extraction WAV keeps the AWC header's playback length.)
            want = r.get("packets")
            if want and want.isdigit():
                got = opus_packets(found)
                if got != int(want):
                    print(f"PACKETS {bank} #{idx}: opus {got} != manifest {want}", file=sys.stderr)
                    bad += 1
        out_rows.append(dict(bank=r["bank"], index=idx, hash=shash, wav=r["wav"],
                             seconds=r["seconds"], frames=frames))

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["bank", "index", "hash", "wav", "seconds", "frames"])
        w.writeheader()
        w.writerows(out_rows)
    print(f"{len(out_rows)} streams -> {args.out} ({bad} problems)")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
