#!/usr/bin/env python
"""Convert a nested WAV tree with one loaded RVC model, preserving structure.

Purpose-built for the story corpus:
    work/audio/wav/lucia_story/audio/sfx/<group>/<bank>/sNNN.wav
 -> work/converted/lucia_story/audio/sfx/<group>/<bank>/sNNN.wav

Contract per file (this is the lipsync gate):
  * output sample rate == source sample rate (48 kHz), mono, s16 PCM
  * output frame count == source frame count, enforced by trim/pad
  * relative path preserved exactly

The model is loaded once for the whole run. Files are processed in a single
process; a CUDA stream is reused, so per-file overhead is the f0 + HuBERT pass,
not model init.

Usage
-----
# quick throughput probe on 50 files
python convert_tree.py --input .../lucia_story --output .../converted/lucia_story \
    --pth <model.pth> --index "<added_IVF*.index>" --limit 50

# full run, resumable (skips files already written)
python convert_tree.py --input ... --output ... --pth ... --index ... --resume
"""
import argparse
import glob
import json
import os
import sys
import time
import wave

import numpy as np


def read_wav_info(path):
    with wave.open(path, "rb") as w:
        return {"frames": w.getnframes(), "rate": w.getframerate(),
                "ch": w.getnchannels(), "width": w.getsampwidth()}


def read_pcm(path):
    with wave.open(path, "rb") as w:
        rate, width, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
        raw = w.readframes(w.getnframes())
    if width == 2:
        a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        a = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    elif width == 1:
        a = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"unsupported width {width}")
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return np.ascontiguousarray(a, dtype=np.float32), rate


def write_s16_mono(path, audio, rate):
    pcm = np.clip(audio, -1.0, 1.0)
    data = (pcm * 32767.0).astype("<i2").tobytes()
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data)
    os.replace(tmp, path)  # atomic: a killed run never leaves a half file


def fit_length(audio, frames):
    n = len(audio)
    if n == frames:
        return audio, 0
    if n > frames:
        return audio[:frames], n - frames
    return np.concatenate([audio, np.zeros(frames - n, dtype=audio.dtype)]), n - frames


def resample_to(audio, src_rate, dst_rate):
    """Resample with soxr VHQ when available, else librosa."""
    if src_rate == dst_rate:
        return audio
    try:
        import soxr
        return soxr.resample(audio, src_rate, dst_rate, quality="VHQ").astype(np.float32)
    except ImportError:
        import librosa
        return librosa.resample(audio, orig_sr=src_rate, target_sr=dst_rate,
                                res_type="soxr_vhq").astype(np.float32)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--pth", required=True)
    ap.add_argument("--index", default="")
    ap.add_argument("--applio-root", default=r"E:\GAME\GTA6\_downloads\applio-src\Applio-3.7.2")
    ap.add_argument("--pitch", type=int, default=0)
    ap.add_argument("--f0", default="rmvpe", choices=["rmvpe", "fcpe", "harvest", "crepe"])
    ap.add_argument("--index-rate", type=float, default=0.5)
    ap.add_argument("--protect", type=float, default=0.33)
    ap.add_argument("--volume-envelope", type=float, default=1.0)
    ap.add_argument("--embedder", default="contentvec")
    ap.add_argument("--limit", type=int, default=0, help="0 = everything")
    ap.add_argument("--resume", action="store_true",
                    help="skip files whose output already exists with the right size")
    ap.add_argument("--report-every", type=int, default=100)
    a = ap.parse_args()

    if a.index and "*" in a.index:
        hits = glob.glob(a.index)
        a.index = sorted(hits)[0] if hits else ""
    # Resolve paths BEFORE we chdir into the Applio tree below.
    a.input = os.path.abspath(a.input)
    a.output = os.path.abspath(a.output)
    a.pth = os.path.abspath(a.pth)
    if a.index:
        a.index = os.path.abspath(a.index)
    if not os.path.isfile(a.pth):
        print(f"Missing model: {a.pth}", file=sys.stderr)
        return 2

    files = []
    for dp, _dn, fns in os.walk(a.input):
        for fn in sorted(fns):
            if fn.lower().endswith(".wav"):
                files.append(os.path.join(dp, fn))
    files.sort()
    if a.limit:
        files = files[: a.limit]
    if not files:
        print(f"No WAVs under {a.input}", file=sys.stderr)
        return 2

    os.makedirs(a.output, exist_ok=True)
    print(f"Converting {len(files)} files (model loaded once)")
    print(f"  in : {a.input}\n  out: {a.output}")

    sys.path.insert(0, a.applio_root)
    os.chdir(a.applio_root)
    from rvc.infer.infer import VoiceConverter  # noqa: E402
    conv = VoiceConverter()

    rows, failures = [], []
    t0 = time.time()
    src_sec = 0.0
    done = 0
    for i, path in enumerate(files, 1):
        rel = os.path.relpath(path, a.input)
        dst = os.path.join(a.output, rel)
        ref = read_wav_info(path)
        if a.resume and os.path.isfile(dst):
            try:
                if read_wav_info(dst)["frames"] == ref["frames"]:
                    src_sec += ref["frames"] / ref["rate"]
                    continue
            except Exception:  # noqa: BLE001
                pass
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        src_sec += ref["frames"] / ref["rate"]
        tmp = dst + ".rvc.wav"
        try:
            conv.convert_audio(
                audio_input_path=path, audio_output_path=tmp,
                model_path=a.pth, index_path=a.index or "",
                pitch=a.pitch, f0_method=a.f0, index_rate=a.index_rate,
                volume_envelope=a.volume_envelope, protect=a.protect,
                embedder_model=a.embedder, export_format="WAV",
                # NOTE: resample_sr only relabels the WAV header in Applio; it
                # does NOT resample. Passing >0 here writes 40 kHz samples with
                # a 48 kHz header, which silently shortens every line by the
                # rate ratio (~17%). Always pass 0 and resample ourselves.
                resample_sr=0,
            )
            audio, got_rate = read_pcm(tmp)
            audio = resample_to(audio, got_rate, ref["rate"])
            audio, _ = fit_length(audio, ref["frames"])
            write_s16_mono(dst, audio, ref["rate"])
            done += 1
            out_frames = read_wav_info(dst)["frames"]
            rows.append({"src": rel.replace(os.sep, "/"),
                         "src_frames": ref["frames"], "out_frames": out_frames,
                         "drift": out_frames - ref["frames"], "ok": True})
        except Exception as e:  # noqa: BLE001
            failures.append({"src": rel.replace(os.sep, "/"),
                             "error": f"{type(e).__name__}: {e}"})
        finally:
            if os.path.isfile(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        if i % a.report_every == 0 or i == len(files):
            el = time.time() - t0
            rate = src_sec / el if el else 0
            print(f"  [{i}/{len(files)}] {src_sec/60:.1f} audio-min in "
                  f"{el/60:.1f} wall-min ({rate:.2f}x realtime, "
                  f"{60*rate:.0f} audio-s per wall-min)", flush=True)

    el = time.time() - t0
    drift = [r for r in rows if r["drift"] != 0]
    report = {
        "input": a.input, "output": a.output, "pth": a.pth, "index": a.index,
        "params": {"pitch": a.pitch, "f0": a.f0, "index_rate": a.index_rate,
                   "protect": a.protect},
        "files_total": len(files), "converted": done, "failed": len(failures),
        "audio_minutes": round(src_sec / 60, 3),
        "wall_seconds": round(el, 2),
        "realtime_factor": round(src_sec / el, 3) if el else None,
        "audio_min_per_wall_min": round(src_sec / 60 / (el / 60), 3) if el else None,
        "frame_drift_count": len(drift),
        "failures": failures[:100],
    }
    with open(os.path.join(a.output, "_tree_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nDone: {done} converted, {len(failures)} failed")
    print(f"  audio {src_sec/60:.2f} min in {el/60:.2f} wall min "
          f"= {src_sec/el:.2f}x realtime ({src_sec/60/(el/60):.2f} audio-min/wall-min)")
    print(f"  frame drift: {len(drift)}")
    print(f"  report: {os.path.join(a.output, '_tree_report.json')}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
