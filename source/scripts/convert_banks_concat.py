#!/usr/bin/env python
"""Bulk-convert a bank's lines with one RVC call per bank (concatenate, convert, split).

Per-file RVC calls cost ~1.5-2 s of overhead each, which makes thousands of short lines
impractical. This concatenates a bank's clips with a short silence between them, converts the
whole concatenation once, then splits it back by the scaled cumulative clip boundaries. Each
output is resampled to the source rate and trimmed/zero-padded to the source frame count.

Boundaries: out boundary i = round(cumulative_input_samples[i] * (output_samples / input_samples)).
The silence separators absorb RVC's small time drift, and the mod builder enforces each clip's
exact frame count again.

Usage:
  python convert_banks_concat.py --manifest work/audio/streams_lucia_story_final.csv \
    --source-root work/audio/wav/lucia_story --output-root work/converted/lucia_story \
    --pth voice/models/mandy/mandy_final.pth [--banks bank1,bank2] [--limit-banks N] \
    [--pitch 0] [--f0 rmvpe] [--silence 0.25] [--applio-root ...]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import wave

import numpy as np
import av

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools', 'audio'))
from postfix import shelf_db_fn, presence_db_fn, apply_gain_curve, gain_to  # noqa: E402


def read_wav(path):
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1).astype(np.int16)
        return rate, data


def write_wav(path, rate, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


def resample(data, src_rate, dst_rate):
    if src_rate == dst_rate:
        return data
    r = av.AudioResampler(format="s16", layout="mono", rate=dst_rate)
    fr = av.AudioFrame.from_ndarray(data.reshape(1, -1), format="s16", layout="mono")
    fr.sample_rate = src_rate
    fr.pts = 0
    out = []
    for f in r.resample(fr):
        out.append(f.to_ndarray().reshape(-1))
    for f in r.resample(None):
        out.append(f.to_ndarray().reshape(-1))
    return np.concatenate(out) if out else np.zeros(0, dtype=np.int16)


def fit(data, n):
    if len(data) == n:
        return data
    return data[:n] if len(data) > n else np.pad(data, (0, n - len(data)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--output-root", required=True)
    ap.add_argument("--pth", required=True)
    ap.add_argument("--applio-root", default=r"E:\GAME\GTA6\_downloads\applio-src\Applio-3.7.2")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pitch", type=int, default=0)
    ap.add_argument("--f0", default="rmvpe")
    ap.add_argument("--index-path", default="")
    ap.add_argument("--index-rate", type=float, default=0.5)
    ap.add_argument("--protect", type=float, default=0.5)
    ap.add_argument("--clarity", default="on", choices=["on", "off"],
                    help="restore source RMS and lift >2 kHz (RVC output is dull/quiet)")
    ap.add_argument("--shelf-db", type=float, default=5.0,
                    help="high-shelf boost when --clarity-mode shelf")
    ap.add_argument("--clarity-mode", default="presence", choices=["presence", "shelf"],
                    help="presence: bell boost around 3 kHz (keeps sibilance sane); shelf: everything above 2 kHz")
    ap.add_argument("--presence-db", type=float, default=7.0,
                    help="bell boost for --clarity-mode presence")
    ap.add_argument("--chunk-minutes", type=float, default=8.0,
                    help="split a bank's concatenation into chunks of at most this many minutes "
                         "(long inputs stall or fail inside RVC)")
    ap.add_argument("--silence", type=float, default=0.25)
    ap.add_argument("--model-sr", type=int, default=40000,
                    help="sample rate of the model's output samples (Applio writes 40 kHz data "
                         "with a relabelled header when resample_sr is set; read the model config)")
    ap.add_argument("--banks", default="", help="comma-separated mod_path substrings to include")
    ap.add_argument("--limit-banks", type=int, default=0)
    ap.add_argument("--report", default="")
    a = ap.parse_args()

    rows = list(__import__("csv").DictReader(open(a.manifest, encoding="utf-8-sig")))
    groups = {}
    for r in rows:
        key = r.get("mod_path") or r["bank"]
        if a.banks and not any(b in key for b in a.banks.split(",")):
            continue
        groups.setdefault(key, []).append(r)
    order = sorted(groups)
    if a.limit_banks:
        order = order[: a.limit_banks]

    summary = {"banks": 0, "clips": 0, "ok": 0, "failed": 0, "audio_seconds": 0.0,
               "wall_seconds": 0.0, "drift": 0, "rows": []}
    t_all = time.time()
    sil = None

    for bi, bank in enumerate(order, 1):
        items = sorted(groups[bank], key=lambda r: int(r["index"]))
        clips, total = [], 0
        for r in items:
            src = os.path.normpath(r["wav"])
            if not r.get("wav") or not os.path.exists(src):
                clips.append((r, None, 0))
                continue
            rate, data = read_wav(src)
            if sil is None:
                sil = np.zeros(int(a.silence * rate), dtype=np.int16)
            clips.append((r, data, rate))
            total += len(data) + len(sil)
        if not any(c[1] is not None for c in clips):
            continue

        sr = clips[0][2] or 48000
        # Long banks (up to 165 min in story000) cannot go through RVC as one input: chunk the
        # concatenation into pieces of at most --chunk-minutes, converting each and splitting it.
        max_samples = int(a.chunk_minutes * 60 * sr)
        chunks, cur, cur_len = [], [], 0
        for c in clips:
            if c[1] is None:
                continue
            n = len(c[1]) + len(sil)
            if cur and cur_len + n > max_samples:
                chunks.append(cur)
                cur, cur_len = [], 0
            cur.append(c)
            cur_len += n
        if cur:
            chunks.append(cur)

        print(f"[{bi}/{len(order)}] {bank}: {len(items)} clips, {total/sr/60:.2f} min audio, "
              f"{len(chunks)} chunk(s)", flush=True)

        for ci, chunk in enumerate(chunks, 1):
            parts, spans, cum = [], [], 0
            for r, data, rate in chunk:
                parts.append(data)
                spans.append((cum, cum + len(data)))
                cum += len(data)
                parts.append(sil)
                cum += len(sil)
            audio = np.concatenate(parts[:-1])

            work = tempfile.mkdtemp(prefix="mbank_")
            src_wav = os.path.join(work, "in", "bank.wav")
            out_dir = os.path.join(work, "out")
            os.makedirs(os.path.dirname(src_wav), exist_ok=True)
            os.makedirs(out_dir)
            write_wav(src_wav, sr, audio)
            cmd = [a.python, "-P", os.path.join(a.applio_root, "core.py"), "batch-infer",
                   "--input-folder", os.path.dirname(src_wav), "--output-folder", out_dir,
                   "--pth-path", os.path.abspath(a.pth), "--index-path", a.index_path,
                   "--pitch", str(a.pitch), "--f0-method", a.f0, "--index-rate", str(a.index_rate),
                   "--protect", str(a.protect), "--export-format", "WAV"]
            t0 = time.time()
            r = subprocess.run(cmd, cwd=a.applio_root, capture_output=True, text=True)
            dt = time.time() - t0
            outs = [p for p in os.listdir(out_dir) if p.endswith(".wav")]
            if r.returncode != 0 or not outs:
                print(f"  chunk {ci}/{len(chunks)} FAILED:", (r.stderr or r.stdout).strip()[-300:], flush=True)
                summary["failed"] += len(chunk)
                __import__("shutil").rmtree(work, ignore_errors=True)
                continue
            # Applio's output WAV header may claim resample_sr while the samples are the model rate
            # (resample_sr only relabels the header), so trust --model-sr for the data.
            _hdr_rate, odata = read_wav(os.path.join(out_dir, outs[0]))
            orate = a.model_sr
            odata = resample(odata, orate, sr)
            ratio = (len(odata) / len(audio)) if audio.size else 1.0
            if not (0.97 <= ratio <= 1.03):
                print(f"  warning: duration ratio {ratio:.4f} (expected ~1.0)", flush=True)

            # split by scaled clip spans (silences are not part of any clip)
            for (r, data, rate), (a0, b0) in zip(chunk, spans):
                start = int(round(a0 * ratio))
                end = int(round(b0 * ratio))
                seg = odata[start:end]
                seg = fit(resample(seg, sr, rate) if rate != sr else seg, len(data))
                # RVC's vocoder loses ~40% level and 6-12 dB above 2 kHz, which reads as dull
                # or hoarse. Restore the source's RMS and lift the presence band (opt out with
                # --clarity off).
                if a.clarity:
                    segf = seg.astype(np.float32) / 32768.0
                    if a.clarity_mode == "presence":
                        segf = apply_gain_curve(segf, rate, presence_db_fn(a.presence_db))
                    else:
                        segf = apply_gain_curve(segf, rate, shelf_db_fn(a.shelf_db))
                    g = gain_to(data.astype(np.float32) / 32768.0, segf)
                    if np.isfinite(g) and g > 0:
                        segf = segf * min(g, 8.0)
                    peak = float(np.max(np.abs(segf))) if segf.size else 0.0
                    if peak > 0.99:
                        segf = segf * (0.99 / peak)
                    seg = np.clip(segf, -1.0, 1.0) * 32767.0
                    seg = seg.astype(np.int16)
                rel = os.path.relpath(os.path.normpath(r["wav"]), os.path.abspath(a.source_root))
                dst = os.path.join(a.output_root, rel)
                write_wav(dst, rate, seg)
                with wave.open(dst, "rb") as w:
                    if w.getnframes() != len(data):
                        summary["drift"] += 1
                summary["ok"] += 1
                summary["clips"] += 1
            summary["audio_seconds"] += len(audio) / sr
            summary["wall_seconds"] += dt
            print(f"  chunk {ci}/{len(chunks)}: {len(audio)/sr/60:.1f} min in {dt:.1f}s, ratio {ratio:.4f}",
                  flush=True)
            __import__("shutil").rmtree(work, ignore_errors=True)
        summary["banks"] += 1


    summary["wall_seconds_total"] = round(time.time() - t_all, 1)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
    print(json.dumps({k: summary[k] for k in ("banks", "clips", "ok", "failed", "drift",
                                             "audio_seconds", "wall_seconds", "wall_seconds_total")},
                     indent=2))


if __name__ == "__main__":
    main()
