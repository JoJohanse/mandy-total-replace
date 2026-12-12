#!/usr/bin/env python
"""Finalize raw Applio output into game-ready audio: resample -> exact length -> clarity fix.

Pipeline (per file):
  1. read raw RVC output (typically 40 kHz samples, even if the WAV header says otherwise)
  2. resample to the source file's rate with PyAV/swresample
  3. trim or zero-pad to the source's exact frame count (lipsync safety)
  4. optional clarity repair (`--mode shelf` by default): RMS-match the source and lift
     everything above ~2 kHz, because RVC's vocoder loses 6-12 dB there and ~40% level

Usage:
  python -P finalize.py --src work/audio/wav/lucia_story --raw <raw applio dir> \
      --out work/converted/lucia_story [--model-sr 40000] [--mode shelf|none|match] [--shelf-db 5]
"""
import argparse
import os
import sys
import wave

import numpy as np
import av

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from postfix import shelf_db_fn, presence_db_fn, match_db_fn, apply_gain_curve, gain_to, rms  # noqa: E402


def read(p):
    with wave.open(p, "rb") as w:
        rate = w.getframerate()
        ch = w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        if ch > 1:
            x = x.reshape(-1, ch).mean(axis=1)
    return rate, x


def write(p, rate, x):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    y = np.clip(x, -1.0, 1.0) * 32767.0
    with wave.open(p, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(y.astype("<i2").tobytes())


def resample(x, src_rate, dst_rate):
    if src_rate == dst_rate:
        return x
    r = av.AudioResampler(format="s16", layout="mono", rate=dst_rate)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    fr = av.AudioFrame.from_ndarray(pcm.reshape(1, -1), format="s16", layout="mono")
    fr.sample_rate = src_rate
    fr.pts = 0
    out = [p.to_ndarray().reshape(-1) for p in r.resample(fr)]
    out += [p.to_ndarray().reshape(-1) for p in r.resample(None)]
    y = np.concatenate(out).astype(np.float32) / 32768.0 if out else np.zeros(0, np.float32)
    return y


def fit(x, n):
    if len(x) == n:
        return x
    return x[:n] if len(x) > n else np.pad(x, (0, n - len(x)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="folder of source WAVs (paths mirrored into --out)")
    ap.add_argument("--raw", required=True, help="folder of raw Applio outputs, same relative layout")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model-sr", type=int, default=40000)
    ap.add_argument("--mode", default="presence", choices=["none", "shelf", "presence", "match"])
    ap.add_argument("--presence-db", type=float, default=9.0)
    ap.add_argument("--shelf-db", type=float, default=5.0)
    ap.add_argument("--max-boost", type=float, default=6.0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    pairs = []
    for dirpath, _dn, files in os.walk(a.raw):
        for f in files:
            if not f.endswith(".wav"):
                continue
            rp = os.path.join(dirpath, f)
            rel = os.path.relpath(rp, a.raw)
            sp = os.path.join(a.src, rel)
            if os.path.exists(sp):
                pairs.append((sp, rp, rel))
    pairs.sort()
    if a.limit:
        pairs = pairs[: a.limit]
    if not pairs:
        print("no pairs (check that --raw has the same relative layout as --src)", file=sys.stderr)
        return 1

    done = skipped = 0
    for sp, rp, rel in pairs:
        srate, sx = read(sp)
        _rrate, raw = read(rp)
        y = resample(raw, a.model_sr, srate)
        y = fit(y, len(sx))
        if a.mode == "shelf":
            y = apply_gain_curve(y, srate, shelf_db_fn(a.shelf_db))
        elif a.mode == "presence":
            y = apply_gain_curve(y, srate, presence_db_fn(a.presence_db))
        elif a.mode == "match":
            y = apply_gain_curve(y, srate, match_db_fn(sx, y, srate, a.max_boost))
        if a.mode != "none" or True:
            g = gain_to(sx, y)
            if np.isfinite(g) and g > 0:
                y = y * min(g, 8.0)
        peak = float(np.max(np.abs(y))) if y.size else 0.0
        if peak > 0.99:
            y = y * (0.99 / peak)
        write(os.path.join(a.out, rel), srate, y)
        done += 1
    print(f"{done} finalized -> {a.out} (mode={a.mode}, model_sr={a.model_sr}, {skipped} skipped)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
