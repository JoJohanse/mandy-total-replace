#!/usr/bin/env python3
"""Objective checks for converted voice lines (no listening required).

For each source/converted pair:
  - duration and sample-rate equality (reported; use compare_timing.py for the strict gate)
  - spectral envelope correlation: how much the timbre moved (low = changed)
  - pitch (f0) median difference in semitones: should stay close (content/prosody kept)
  - energy-envelope correlation: timing of speech kept

Usage:
    python -P eval_conversion.py --source work/audio/wav/lucia --converted work/converted/lucia \
        [--limit 50] [--report work/eval.csv]
Prints a summary: pairs, median timbre distance, median |Δf0| semitones, envelope corr.
"""
import argparse
import csv
import os
import sys
import wave

import numpy as np


def read(path):
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
        return rate, data


def frames(x, n=1024, hop=256):
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    count = 1 + (len(x) - n) // hop
    return np.stack([x[i * hop:i * hop + n] for i in range(count)])


def log_mel_like(x, rate):
    spec = np.abs(np.fft.rfft(frames(x) * np.hanning(1024), axis=1))
    # coarse bark-ish bands: average the linear spectrum into 40 bands
    edges = np.linspace(0, spec.shape[1], 41).astype(int)
    bands = np.stack([spec[:, a:b].mean(axis=1) for a, b in zip(edges[:-1], edges[1:])], axis=1)
    return np.log1p(bands * 100.0)


def f0_median(x, rate):
    """Very small autocorrelation f0 tracker on voiced 40 ms frames (60-400 Hz)."""
    vals = []
    win = int(0.04 * rate)
    hop = int(0.02 * rate)
    lo, hi = int(rate / 400), int(rate / 60)
    for i in range(0, max(0, len(x) - win), hop):
        seg = x[i:i + win]
        if np.sqrt(np.mean(seg ** 2)) < 0.02:
            continue
        seg = seg - seg.mean()
        corr = np.correlate(seg, seg, mode="full")[win - 1:]
        if corr[0] <= 0:
            continue
        corr = corr / corr[0]
        region = corr[lo:hi]
        if len(region) == 0:
            continue
        lag = lo + int(np.argmax(region))
        if corr[lag] > 0.3:
            vals.append(rate / lag)
    return float(np.median(vals)) if vals else float("nan")


def envelope(x, rate):
    hop = int(0.01 * rate)
    n = len(x) // hop
    if n < 2:
        return np.zeros(2)
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
    return e


def corr(a, b):
    n = min(len(a), len(b))
    if n < 2:
        return float("nan")
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d else float("nan")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--converted", required=True)
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--report", default=None)
    args = ap.parse_args(argv)

    pairs = []
    for dirpath, _, files in os.walk(args.converted):
        for f in files:
            if not f.endswith(".wav"):
                continue
            src = os.path.join(args.source, os.path.relpath(os.path.join(dirpath, f), args.converted))
            if os.path.exists(src):
                pairs.append((src, os.path.join(dirpath, f)))
    pairs.sort()
    pairs = pairs[: args.limit]
    if not pairs:
        print("no matching pairs", file=sys.stderr)
        return 1

    rows = []
    for src, dst in pairs:
        sr, a = read(src)
        dr, b = read(dst)
        mb_src, mb_dst = log_mel_like(a, sr), log_mel_like(b, dr)
        # compare the timbre of equally long parts
        n = min(len(mb_src), len(mb_dst))
        tim = corr(mb_src[:n].mean(axis=0), mb_dst[:n].mean(axis=0))
        f_src, f_dst = f0_median(a, sr), f0_median(b, dr)
        semis = 12 * np.log2(f_dst / f_src) if f_src and f_dst and f_src > 0 and f_dst > 0 else float("nan")
        env = corr(envelope(a, sr), envelope(b, dr))
        rows.append(dict(file=os.path.relpath(dst, args.converted), timbre_corr=tim,
                         f0_src=f_src, f0_dst=f_dst, f0_semitones=semis,
                         envelope_corr=env, src_s=len(a) / sr, dst_s=len(b) / dr))

    def med(key):
        vals = [r[key] for r in rows if isinstance(r[key], float) and not np.isnan(r[key])]
        return float(np.median(vals)) if vals else float("nan")

    print(f"pairs: {len(rows)}")
    print(f"timbre (spectral envelope) correlation: median {med('timbre_corr'):.3f}  "
          f"(1.0 = unchanged, lower = timbre moved)")
    print(f"|f0| shift: median {abs(med('f0_semitones')):.2f} semitones, "
          f"median f0 {med('f0_src'):.1f} -> {med('f0_dst'):.1f} Hz")
    print(f"energy envelope correlation: median {med('envelope_corr'):.3f} (timing kept)")

    if args.report:
        with open(args.report, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print("report:", args.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
