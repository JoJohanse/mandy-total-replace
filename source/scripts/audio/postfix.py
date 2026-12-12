#!/usr/bin/env python
"""Repair common RVC output defects while keeping the converted timbre.

Two defects dominate our measurements (6 real story lines, 48 kHz mono):
  1. level drops to ~0.55-0.83 of the source RMS;
  2. the 2-4 kHz band (presence / intelligibility) drops by 6-12 dB, which reads as
     muffled or "hoarse" rather than as noise.

Modes:
  --mode rms      match the output RMS to the source (gain only)
  --mode shelf    rms + a fixed high-shelf boost (default +5 dB above 2 kHz)
  --mode match    rms + a per-file spectral correction towards the source's long-term
                  average spectrum, limited to --max-boost dB so the Mandy timbre survives

The correction is applied in the frequency domain with a smooth gain curve, so it does not
introduce ringing; phase is left untouched (zero-phase filtering via real FFT).

Usage:
  python -P postfix.py --src <src dir> --conv <conv dir> --out <dir> --mode shelf --shelf-db 5
"""
import argparse
import os
import sys
import wave

import numpy as np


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


def rms(x):
    return float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0


def gain_to(src, dst):
    a, b = rms(src), rms(dst)
    return (a / b) if b > 0 else 1.0


def apply_gain_curve(x, rate, gain_db_fn):
    """Zero-phase filter: real FFT, multiply by a smooth magnitude curve."""
    n = len(x)
    if n < 64:
        return x
    pad = 1 << int(np.ceil(np.log2(n + 1)))
    spec = np.fft.rfft(x, pad)
    freqs = np.fft.rfftfreq(pad, 1.0 / rate)
    curve = 10 ** (np.array([gain_db_fn(f) for f in freqs]) / 20.0)
    y = np.fft.irfft(spec * curve, pad)[:n]
    return y


def shelf_db_fn(shelf_db, knee=2000.0, width=800.0):
    def fn(f):
        # smooth transition 0 dB below knee-width, shelf_db above knee+width
        if f <= knee - width:
            return 0.0
        if f >= knee + width:
            return shelf_db
        t = (f - (knee - width)) / (2 * width)
        return shelf_db * (t * t * (3 - 2 * t))  # smoothstep
    return fn


def presence_db_fn(boost_db, center=3000.0, octaves=1.6):
    """A bell boost around `center` Hz, `octaves` wide, 0 dB outside it.

    Better than a high shelf for RVC output: the vocoder loses the 2-5 kHz presence band but
    keeps (or over-produces) 6-12 kHz sibilance, so a shelf makes speech hissy.
    """
    lo = center / (2 ** (octaves / 2))
    hi = center * (2 ** (octaves / 2))

    def fn(f):
        if f <= lo or f >= hi:
            return 0.0
        if f < center:
            t = (f - lo) / max(center - lo, 1.0)
        else:
            t = (hi - f) / max(hi - center, 1.0)
        t = min(max(t, 0.0), 1.0)
        return boost_db * (t * t * (3 - 2 * t))
    return fn


def ltas_db(x, rate, bands=48):
    n = 2048
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    hop = 1024
    frames = [x[i:i + n] * np.hanning(n) for i in range(0, len(x) - n + 1, hop)]
    S = np.mean(np.stack([np.abs(np.fft.rfft(f)) for f in frames]), axis=0) + 1e-9
    freqs = np.fft.rfftfreq(n, 1.0 / rate)
    edges = np.geomspace(60, min(rate / 2 - 100, 16000), bands + 1)
    out, centers = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (freqs >= lo) & (freqs < hi)
        if m.any():
            out.append(20 * np.log10(S[m].mean()))
            centers.append(float(np.sqrt(lo * hi)))
    return np.array(centers), np.array(out)


def match_db_fn(src, conv, rate, max_boost=6.0):
    fc, sc = ltas_db(src, rate)
    _, cc = ltas_db(conv, rate)
    delta = np.clip(sc - cc, -3.0, max_boost)  # never cut, cap the boost
    def fn(f):
        return float(np.interp(f, fc, delta, left=delta[0], right=delta[-1]))
    return fn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--conv", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="shelf", choices=["rms", "shelf", "match"])
    ap.add_argument("--shelf-db", type=float, default=5.0)
    ap.add_argument("--max-boost", type=float, default=6.0)
    a = ap.parse_args()

    pairs = []
    for dirpath, _dn, files in os.walk(a.conv):
        for f in files:
            if not f.endswith(".wav"):
                continue
            c = os.path.join(dirpath, f)
            rel = os.path.relpath(c, a.conv)
            s = os.path.join(a.src, rel)
            if os.path.exists(s):
                pairs.append((s, c, rel))
    if not pairs:
        print("no source/converted pairs", file=sys.stderr)
        return 1

    done = 0
    for s, c, rel in sorted(pairs):
        rs, xs = read(s)
        rc, xc = read(c)
        if rs != rc or len(xs) != len(xc):
            continue
        y = xc
        if a.mode in ("shelf", "match"):
            fn = shelf_db_fn(a.shelf_db) if a.mode == "shelf" else match_db_fn(xs, xc, rc, a.max_boost)
            y = apply_gain_curve(xc, rc, fn)
        y = y * gain_to(xs, y)
        # keep the source's exact length; clamp peaks instead of allowing clipping
        if len(y) > len(xs):
            y = y[: len(xs)]
        elif len(y) < len(xs):
            y = np.pad(y, (0, len(xs) - len(y)))
        peak = float(np.max(np.abs(y))) if y.size else 0.0
        if peak > 0.99:
            y = y * (0.99 / peak)
        write(os.path.join(a.out, rel), rc, y)
        done += 1
    print(f"{done} files -> {a.out} (mode={a.mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
