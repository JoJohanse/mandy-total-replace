#!/usr/bin/env python3
"""Verify converted voice lines against their sources.

For every converted WAV, find the source WAV with the same name and check that:
  - channel count and sample rate match
  - frame count matches exactly (timing/lipsync safety)
  - duration difference is 0 ms
  - the converted file is not silent and not clipped

Usage:
    python -I compare_timing.py <source_dir> <converted_dir> [--report report.csv]

Exit code 0 when every converted file passes, 1 when at least one fails.
Stdlib only (wave/audioop-free), so it runs on any Python.
"""
import argparse
import csv
import os
import struct
import sys


def read_wav_info(path):
    with open(path, "rb") as f:
        head = f.read(12)
        if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise ValueError(f"{path}: not a RIFF/WAVE file")
        rate = channels = width = frames = None
        while True:
            chunk = f.read(8)
            if len(chunk) < 8:
                break
            cid, size = chunk[:4], struct.unpack("<I", chunk[4:])[0]
            if cid == b"fmt ":
                fmt = f.read(size)
                if len(fmt) < 16:
                    raise ValueError(f"{path}: short fmt chunk")
                _, channels, rate, _, _, width = struct.unpack("<HHIIHH", fmt[:16])
                if size % 2:
                    f.read(1)
            elif cid == b"data":
                frames = size // (channels * width) if channels and width else 0
                f.seek(size + (size % 2), os.SEEK_CUR)
                break
            else:
                f.seek(size + (size % 2), os.SEEK_CUR)
        if None in (rate, channels, width, frames):
            raise ValueError(f"{path}: incomplete WAV header")
        return dict(rate=rate, channels=channels, width=width, frames=frames,
                    seconds=frames / rate if rate else 0.0)


def peak_level(path, limit_bytes=8 * 1024 * 1024):
    """Rough peak of 16-bit PCM (first `limit_bytes` of the data chunk)."""
    with open(path, "rb") as f:
        data = f.read()
    i = data.find(b"data")
    if i < 0:
        return 0
    body = data[i + 8:i + 8 + limit_bytes]
    body = body[: len(body) - (len(body) % 2)]
    if not body:
        return 0
    return max(abs(v) for v in struct.unpack("<%dh" % (len(body) // 2), body))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("source_dir")
    ap.add_argument("converted_dir")
    ap.add_argument("--report", default=None)
    args = ap.parse_args(argv)

    rows, failures = [], 0
    names = []
    for dirpath, _dn, files in os.walk(args.converted_dir):
        for f in files:
            if f.lower().endswith(".wav"):
                names.append(os.path.relpath(os.path.join(dirpath, f), args.converted_dir))
    names.sort()
    if not names:
        print("no converted .wav files", file=sys.stderr)
        return 1

    for name in names:
        src = os.path.join(args.source_dir, name)
        dst = os.path.join(args.converted_dir, name)
        row = dict(file=name, ok="", source="", converted="", note="")
        if not os.path.exists(src):
            row.update(ok="FAIL", note="no matching source")
            failures += 1
            rows.append(row)
            continue
        try:
            a, b = read_wav_info(src), read_wav_info(dst)
            peak = peak_level(dst)
        except (ValueError, OSError) as e:
            row.update(ok="FAIL", note=str(e))
            failures += 1
            rows.append(row)
            continue

        problems = []
        if a["rate"] != b["rate"]:
            problems.append(f"rate {a['rate']}->{b['rate']}")
        if a["channels"] != b["channels"]:
            problems.append(f"channels {a['channels']}->{b['channels']}")
        if a["frames"] != b["frames"]:
            problems.append(f"frames {a['frames']}->{b['frames']}")
        if peak == 0:
            problems.append("silent")
        if peak >= 32760:
            problems.append("clipped")

        row.update(ok="FAIL" if problems else "PASS", source=a["seconds"],
                   converted=b["seconds"], note="; ".join(problems))
        if problems:
            failures += 1
        rows.append(row)

    passed = len(rows) - failures
    print(f"{passed}/{len(rows)} converted files match their source (rate, channels, exact frames)")
    for r in rows:
        if r["ok"] == "FAIL":
            print(f"  FAIL {r['file']}: {r['note']}")

    if args.report:
        with open(args.report, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"report: {args.report}")

    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
