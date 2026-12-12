#!/usr/bin/env python3
"""Turn converted Lucia lines into a vicerpf mod tree for GTA VI's AWC streams.

Input : work/audio/streams_lucia.csv  (bank, index, hash, wav, seconds, ...)
        a folder of converted WAVs, same layout as the source WAVs
        (e.g. <lines>/lucia_01/s000.wav), or nothing for an identity build.
Output: <mod>/audio.rpf/sfx/Core.Speech.VOFX.rpf/<bank>.awc/<NNN>_<hash>.opus
        (the layout vicerpf's `mod pack` takes; one Ogg Opus per stream)

Timing safety: a converted line is trimmed or zero-padded to the source's exact frame count,
so the game plays it at the original length (lipsync unchanged). Every write is verified by
decoding the encoded file back and comparing sample counts.

Usage:
    python -P build_mod.py --manifest work/audio/streams_lucia.csv --out modpack \
        [--converted work/converted/lucia] [--bitrate 32k] [--limit N] [--dry-run]
"""
import argparse
import csv
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from encode_ogg import encode  # noqa: E402


def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit(f"{path}: expected 16-bit PCM")
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        ch = w.getnchannels()
        if ch > 1:
            data = data.reshape(-1, ch).mean(axis=1).astype(np.int16)
        return w.getframerate(), data


def write_wav(path, rate, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


def fit_length(data, n):
    if len(data) == n:
        return data
    if len(data) > n:
        return data[:n]
    return np.pad(data, (0, n - len(data)))


def resample(data, src_rate, dst_rate):
    """Sample-rate conversion through PyAV's swresample (windowed sinc, not linear)."""
    if src_rate == dst_rate:
        return data
    import av
    res = av.AudioResampler(format="s16", layout="mono", rate=dst_rate)
    frame = av.AudioFrame.from_ndarray(data.reshape(1, -1), format="s16", layout="mono")
    frame.sample_rate = src_rate
    frame.pts = 0
    out = []
    for f in res.resample(frame):
        out.append(f.to_ndarray().reshape(-1))
    for f in res.resample(None):
        out.append(f.to_ndarray().reshape(-1))
    return np.concatenate(out) if out else np.zeros(0, dtype=np.int16)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True, help="mod folder to write")
    ap.add_argument("--converted", default=None,
                    help="folder of converted WAVs; the source WAV's path below --source-root is mirrored here")
    ap.add_argument("--source-root", default=None,
                    help="source WAV root to mirror into --converted (default: derive from the wav paths)")
    ap.add_argument("--bitrate", default="32k")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    rows = list(csv.DictReader(open(args.manifest, encoding="utf-8-sig")))
    if not rows:
        raise SystemExit("manifest is empty")
    per_bank = {}
    for r in rows:
        key = (r.get("mod_path") or r["bank"])
        per_bank[key] = per_bank.get(key, 0) + 1
    if args.limit:
        rows = rows[: args.limit]

    written = trimmed = padded = skipped = 0
    report = []
    source_root = args.source_root
    if args.converted and not source_root:
        # common prefix of the manifest's wav paths, two levels above the bank folders
        dirs = [os.path.dirname(os.path.dirname(r["wav"].replace("\\", "/"))) for r in rows]
        source_root = os.path.commonpath(dirs) if dirs else None
    for r in rows:
        # rows without a source WAV (e.g. the 19 non-Opus streams) cannot be converted
        if not r.get("wav"):
            skipped += 1
            report.append((r.get("bank", ""), r.get("index", ""), r.get("hash", ""), "no source wav"))
            continue
        # the mod tree mirrors the game-relative path when the manifest gives one
        bank_path = (r.get("mod_path") or r["bank"]).replace("\\", "/")
        bank = os.path.basename(bank_path)
        idx = int(r["index"])
        # the file name's numeric prefix is the stream's position as vicerpf numbers it
        vpos = int(r["vpos"]) if r.get("vpos", "") != "" else idx
        src = r["wav"].replace("\\", "/")
        if not os.path.isabs(src):
            src = os.path.join(os.path.dirname(os.path.abspath(args.manifest)), src)
        if not os.path.exists(src):
            skipped += 1
            report.append((bank, idx, r["hash"], "missing source"))
            continue
        rate, src_data = read_wav(src)
        if args.converted:
            rel = os.path.relpath(src, source_root.replace("\\", "/")) if source_root else f"{bank}/s{idx:03d}.wav"
            cand = os.path.join(args.converted, rel)
            if not os.path.exists(cand):
                skipped += 1
                report.append((bank, idx, r["hash"], f"no converted file {cand}"))
                continue
            crate, cdata = read_wav(cand)
            if crate != rate:
                cdata = resample(cdata, crate, rate)
            n = len(src_data)
            if len(cdata) > n:
                trimmed += 1
            elif len(cdata) < n:
                padded += 1
            data = fit_length(cdata, n)
        else:
            data = src_data

        bank_key = (r.get("mod_path") or r["bank"]).replace("\\", "/")
        rel_bank = os.path.join(args.out, *bank_path.split("/"))
        # vicerpf names a one-sound bank's replacement `<entry>.opus`, and a pack's streams
        # `<entry>/<NNN_hash>.opus`
        if per_bank[bank_key] == 1:
            awc_dir = os.path.dirname(rel_bank)
            name = os.path.basename(rel_bank) + ".opus"
        else:
            awc_dir = rel_bank
            name = f"{vpos:03d}_{r['hash'].lower()}.opus"
        dst = os.path.join(awc_dir, name)
        if args.dry_run:
            written += 1
            report.append((bank, idx, r["hash"], "dry-run"))
            continue

        os.makedirs(awc_dir, exist_ok=True)
        tmp_wav = os.path.join(awc_dir, f".{vpos:03d}_{r['hash']}.wav")
        write_wav(tmp_wav, rate, data)
        try:
            encode(tmp_wav, dst, args.bitrate)
        finally:
            os.remove(tmp_wav)

        # verify: decoded frames must equal the source frame count
        import av
        with av.open(dst) as c:
            st = c.streams.audio[0]
            total = sum(f.samples for f in c.decode(st))
        if total != len(data):
            report.append((bank, idx, shash, f"LENGTH MISMATCH {total}!={len(data)}"))
        else:
            written += 1

    print(f"streams: {len(rows)}  written: {written}  trimmed: {trimmed}  padded: {padded}  skipped: {skipped}")
    bad = [x for x in report if "MISMATCH" in x[3]]
    for x in bad[:20]:
        print("  BAD", x)
    if skipped:
        for x in [x for x in report if x[3] not in ("dry-run",) and "MISMATCH" not in x[3]][:10]:
            print("  skip", x)
    return 0 if not bad and skipped == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
