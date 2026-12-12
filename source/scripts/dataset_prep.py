#!/usr/bin/env python
"""Prepare a folder of speech WAVs into an RVC training dataset.

What it does, in order:
  1. Discovers audio files (recursively by default).
  2. Decodes each with soundfile (falls back to the bundled ffmpeg if needed).
  3. Sums to mono, resamples to the target rate with a high-quality soxr pass.
  4. Trims leading/trailing silence, drops clips shorter than --min-sec,
     and optionally splits long clips on silence.
  5. Applies loudness normalisation (EBU R128-style RMS targeting) so quiet
     streams from a game bank do not train as noise.
  6. Writes 16-bit PCM mono WAVs into <out>/raw/ and a JSON report.

The output folder is what you pass to Applio's `preprocess` command.

Examples
--------
# Mandy bank: 48 kHz WAVs already, fold into one flat folder
python dataset_prep.py --input E:/GAME/GTA6/mandy-totalReplace/work/audio/wav/mandy \
    --out E:/GAME/GTA6/mandy-totalReplace/voice/datasets/mandy --rate 40000

# Lucia lines (conversion source), keep filenames/bank layout for mapping back
python dataset_prep.py --input E:/GAME/GTA6/mandy-totalReplace/work/audio/wav/lucia \
    --out .../voice/datasets/lucia_src --rate 40000 --flat false
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import wave

import numpy as np

try:
    import soundfile as sf
except ImportError:  # pragma: no cover
    sf = None

try:
    import soxr
except ImportError:  # pragma: no cover
    soxr = None

AUDIO_EXT = {".wav", ".flac", ".ogg", ".opus", ".mp3", ".m4a", ".aac", ".wma"}

# Default bundled ffmpeg (installed by this track); override with --ffmpeg
DEFAULT_FFMPEG = r"E:\GAME\GTA6\mandy-totalReplace\tools\ffmpeg\ffmpeg.exe"


def find_audio(root):
    out = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in AUDIO_EXT:
                out.append(os.path.join(dirpath, fn))
    return sorted(out)


def decode(path, rate, ffmpeg):
    """Return float32 mono waveform at `rate` Hz."""
    audio = sr = None
    if sf is not None:
        try:
            audio, sr = sf.read(path, dtype="float32", always_2d=True)
            audio = audio.mean(axis=1)
        except Exception:
            audio = None
    if audio is None:
        # Fallback: decode to raw f32le via ffmpeg
        cmd = [ffmpeg, "-v", "error", "-i", path, "-f", "f32le",
               "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(rate), "-"]
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        audio = np.frombuffer(raw, dtype="<f4").copy()
        sr = rate
    if sr != rate:
        if soxr is not None:
            audio = soxr.resample(audio.astype(np.float32), sr, rate, quality="VHQ")
        else:
            import librosa
            audio = librosa.resample(audio, orig_sr=sr, target_sr=rate,
                                     res_type="soxr_vhq")
    return np.ascontiguousarray(audio, dtype=np.float32), sr


def trim_silence(audio, rate, thresh_db=-45.0, pad=0.05):
    if audio.size == 0:
        return audio
    win = max(1, int(rate * 0.01))
    n = len(audio) // win
    if n < 2:
        return audio
    frames = audio[: n * win].reshape(n, win)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-12)
    loud = np.where(db > thresh_db)[0]
    if loud.size == 0:
        return audio[:0]
    start = max(0, (loud[0] * win) - int(pad * rate))
    end = min(len(audio), ((loud[-1] + 1) * win) + int(pad * rate))
    return audio[start:end]


def normalise(audio, target_dbfs=-20.0, peak_ceiling=0.97):
    rms = float(np.sqrt((audio.astype(np.float64) ** 2).mean() + 1e-12))
    if rms <= 1e-8:
        return audio, 0.0
    cur = 20 * np.log10(rms)
    gain = 10 ** ((target_dbfs - cur) / 20.0)
    out = audio * gain
    peak = float(np.abs(out).max())
    if peak > peak_ceiling:
        out = out * (peak_ceiling / peak)
    return out.astype(np.float32), target_dbfs - cur


def write_wav(path, audio, rate):
    pcm = np.clip(audio, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="Folder of source audio")
    ap.add_argument("--out", required=True, help="Output dataset folder")
    ap.add_argument("--rate", type=int, default=40000,
                    help="Target sample rate (40000 for RVC v2 40k)")
    ap.add_argument("--min-sec", type=float, default=1.0,
                    help="Drop clips shorter than this after trimming")
    ap.add_argument("--max-sec", type=float, default=15.0,
                    help="Split clips longer than this (0 disables)")
    ap.add_argument("--trim-db", type=float, default=-45.0,
                    help="Silence gate threshold in dBFS")
    ap.add_argument("--target-dbfs", type=float, default=-20.0,
                    help="Loudness target; -20 is a good RVC training level")
    ap.add_argument("--flat", default="true",
                    help="true: flatten into out/raw; false: keep relative tree")
    ap.add_argument("--ffmpeg", default=DEFAULT_FFMPEG)
    ap.add_argument("--limit", type=int, default=0, help="Debug: only N files")
    a = ap.parse_args()

    flat = str(a.flat).lower() in ("1", "true", "yes", "y")
    files = find_audio(a.input)
    if a.limit:
        files = files[: a.limit]
    if not files:
        print(f"No audio found under {a.input}", file=sys.stderr)
        return 2

    raw_dir = os.path.join(a.out, "raw")
    if os.path.isdir(raw_dir):
        shutil.rmtree(raw_dir)
    os.makedirs(raw_dir, exist_ok=True)

    report = {"input": a.input, "out": a.out, "rate": a.rate,
              "files_in": len(files), "written": [], "skipped": []}
    total_out_sec = 0.0
    for i, path in enumerate(files, 1):
        rel = os.path.relpath(path, a.input)
        try:
            audio, _ = decode(path, a.rate, a.ffmpeg)
            audio = trim_silence(audio, a.rate, a.trim_db)
            dur = len(audio) / a.rate
            if dur < a.min_sec:
                report["skipped"].append({"file": rel, "reason": f"short {dur:.2f}s"})
                continue
            audio, gain_db = normalise(audio, a.target_dbfs)

            chunks = [audio]
            if a.max_sec and dur > a.max_sec:
                step = int(a.max_sec * a.rate)
                chunks = [audio[j: j + step] for j in range(0, len(audio), step)]

            for ci, chunk in enumerate(chunks):
                if len(chunk) / a.rate < a.min_sec:
                    continue
                if flat:
                    name = f"{i:05d}_{os.path.splitext(os.path.basename(rel))[0]}"
                else:
                    name = os.path.splitext(rel)[0].replace(os.sep, "__")
                if len(chunks) > 1:
                    name += f"_{ci:02d}"
                dst = os.path.join(raw_dir, name + ".wav")
                write_wav(dst, chunk, a.rate)
                d = len(chunk) / a.rate
                total_out_sec += d
                report["written"].append({"src": rel, "wav": os.path.basename(dst),
                                          "sec": round(d, 3), "gain_db": round(gain_db, 2)})
            if i % 25 == 0 or i == len(files):
                print(f"  [{i}/{len(files)}] {total_out_sec/60:.2f} min prepared", flush=True)
        except Exception as e:  # noqa: BLE001
            report["skipped"].append({"file": rel, "reason": f"{type(e).__name__}: {e}"})

    report["files_out"] = len(report["written"])
    report["total_sec"] = round(total_out_sec, 2)
    report["total_min"] = round(total_out_sec / 60, 2)
    with open(os.path.join(a.out, "prep_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nDone. {report['files_out']} clips, {report['total_min']} min at {a.rate} Hz")
    print(f"  raw audio : {raw_dir}")
    print(f"  report    : {os.path.join(a.out, 'prep_report.json')}")
    print(f"  skipped   : {len(report['skipped'])}")
    if total_out_sec < 300:
        print("  WARNING: under 5 minutes of clean speech. RVC can train on this,")
        print("           but expect timbre drift and unstable prosody.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
