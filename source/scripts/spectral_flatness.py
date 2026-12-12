#!/usr/bin/env python
"""Spectral flatness (harshness) per converted clip, compared with its source.

Flatness ~0 means a strongly harmonic/tonal spectrum; ~1 means noise-like.
For speech a low value is normal; a conversion that sounds "buzzy/harsh" tends
to raise it. This is the same axis the mod owner uses (source ~0.09, a harsh
conversion ~0.138), reported here so checkpoint selection can consider it.

Usage:
  python spectral_flatness.py --source <src_dir> --converted <conv_dir>
"""
import argparse
import os
import sys
import wave

import numpy as np


def read(path):
    with wave.open(path, "rb") as w:
        rate, width, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
        raw = w.readframes(w.getnframes())
    if width == 2:
        a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        a = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        a = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, rate


def flatness(x, n=1024, hop=512):
    """Median spectral flatness over voiced frames."""
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    win = np.hanning(n).astype(np.float32)
    vals = []
    for i in range(0, len(x) - n, hop):
        fr = x[i:i + n] * win
        if float(np.sqrt((fr ** 2).mean())) < 0.01:
            continue  # skip silence
        mag = np.abs(np.fft.rfft(fr)) + 1e-12
        # geometric / arithmetic mean of the power spectrum
        g = np.exp(np.log(mag).mean())
        a = mag.mean()
        vals.append(float(g / a))
    if not vals:
        return None
    return float(np.median(vals))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--converted", required=True)
    a = ap.parse_args()

    src_vals, conv_vals = [], []
    for dp, _dn, fns in os.walk(a.converted):
        for fn in sorted(fns):
            if not fn.lower().endswith(".wav"):
                continue
            dst = os.path.join(dp, fn)
            src = os.path.join(a.source, os.path.relpath(dst, a.converted))
            if not os.path.isfile(src):
                continue
            try:
                s, _ = read(src)
                c, _ = read(dst)
            except Exception:  # noqa: BLE001
                continue
            fs, fc = flatness(s), flatness(c)
            if fs is not None:
                src_vals.append(fs)
            if fc is not None:
                conv_vals.append(fc)

    if not src_vals:
        print("no pairs measured", file=sys.stderr)
        return 2
    ms, mc = float(np.median(src_vals)), float(np.median(conv_vals))
    print(f"pairs: {len(src_vals)}")
    print(f"spectral flatness: source median {ms:.4f} -> converted median {mc:.4f} "
          f"(delta {mc - ms:+.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
