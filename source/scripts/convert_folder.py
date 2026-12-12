#!/usr/bin/env python
"""Batch-convert a folder tree of WAVs with a trained RVC model.

Designed for game voice-bank replacement, where every source stream must come
back with the *same length* it went in with, in the *same relative path*.

Two modes:
  --mode inline   load the RVC pipeline once, convert every file in-process
                  (fast; default)
  --mode cli      shell out to Applio's `batch_infer` once per folder
                  (slower, but exercises the upstream code path exactly)

Length fidelity:
  RVC's own splicing can be a few ms off. With --pad-to-source (default on)
  each output is trimmed or zero-padded to the exact source frame count, so a
  game engine that hands the stream a fixed-size buffer stays happy.

Output layout mirrors the input tree:
  <in>/<bank>/s000.wav  ->  <out>/<bank>/s000.wav

Examples
--------
python convert_folder.py \
  --input  E:/GAME/GTA6/mandy-totalReplace/work/audio/wav/lucia \
  --output E:/GAME/GTA6/mandy-totalReplace/work/converted/lucia \
  --pth    E:/GAME/GTA6/mandy-totalReplace/voice/models/mandy/mandy.pth \
  --index  E:/GAME/GTA6/mandy-totalReplace/voice/models/mandy/added_IVF*.index \
  --pitch 0 --f0 rmvpe --index-rate 0.5 --protect 0.33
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


def write_wav_like(path, audio, ref):
    """Write mono float audio as PCM matching the reference file's format."""
    pcm = np.clip(audio, -1.0, 1.0)
    if ref["width"] == 2:
        data = (pcm * 32767.0).astype("<i2").tobytes()
    elif ref["width"] == 4:
        data = (pcm * 2147483647.0).astype("<i4").tobytes()
    else:
        raise ValueError(f"unsupported sample width {ref['width']}")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(ref["width"])
        w.setframerate(ref["rate"])
        w.writeframes(data)


def read_pcm(path):
    """Read a PCM WAV as float32 mono plus its sample rate."""
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        width = w.getsampwidth()
        ch = w.getnchannels()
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


def fit_length(audio, frames):
    """Trim or zero-pad to exactly `frames` samples."""
    n = len(audio)
    if n == frames:
        return audio, 0
    if n > frames:
        return audio[:frames], n - frames
    pad = np.zeros(frames - n, dtype=audio.dtype)
    return np.concatenate([audio, pad]), n - frames


def resample_to(audio, src_rate, dst_rate):
    """Resample to dst_rate; RVC always emits its own training rate (40 kHz)."""
    if src_rate == dst_rate:
        return audio
    try:
        import soxr
        return soxr.resample(audio, src_rate, dst_rate, quality="VHQ").astype(np.float32)
    except ImportError:
        import librosa
        return librosa.resample(audio, orig_sr=src_rate, target_sr=dst_rate,
                                res_type="soxr_vhq").astype(np.float32)


def convert_inline(files, out_root, in_root, args):
    """Convert in-process, reusing one VoiceConverter (it caches the model)."""
    sys.path.insert(0, args.applio_root)
    os.chdir(args.applio_root)

    from rvc.infer.infer import VoiceConverter  # noqa: E402

    conv = VoiceConverter()

    rows = []
    t0 = time.time()
    src_sec = 0.0
    for i, path in enumerate(files, 1):
        rel = os.path.relpath(path, in_root)
        dst = os.path.join(out_root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        ref = read_wav_info(path)
        src_sec += ref["frames"] / ref["rate"]
        tmp = dst + ".rvctmp.wav"
        try:
            conv.convert_audio(
                audio_input_path=path,
                audio_output_path=tmp,
                model_path=args.pth,
                index_path=args.index or "",
                pitch=args.pitch,
                f0_method=args.f0,
                index_rate=args.index_rate,
                volume_envelope=args.volume_envelope,
                protect=args.protect,
                embedder_model=args.embedder,
                export_format="WAV",
                # resample_sr only relabels the header in Applio; pass 0 and
                # resample explicitly, or every line silently shrinks by the
                # rate ratio (40/48 = 17%).
                resample_sr=0,
            )
            audio, got_rate = read_pcm(tmp)
            audio = resample_to(audio, got_rate, ref["rate"])
            drift = 0
            if args.pad_to_source:
                audio, drift = fit_length(audio, ref["frames"])
            write_wav_like(dst, audio, ref)
            if os.path.isfile(tmp):
                os.remove(tmp)
            out_frames = read_wav_info(dst)["frames"]
            rows.append({"src": rel.replace(os.sep, "/"), "out": os.path.basename(dst),
                         "src_frames": ref["frames"], "out_frames": out_frames,
                         "drift": out_frames - ref["frames"], "ok": True})
        except Exception as e:  # noqa: BLE001
            if os.path.isfile(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            rows.append({"src": rel.replace(os.sep, "/"), "ok": False,
                         "error": f"{type(e).__name__}: {e}"})
        if i % 20 == 0 or i == len(files):
            el = time.time() - t0
            print(f"  [{i}/{len(files)}] {src_sec/60:.1f} audio-min in "
                  f"{el/60:.1f} wall-min ({src_sec/el:.2f}x realtime)", flush=True)
    elapsed = time.time() - t0
    return rows, elapsed, src_sec


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--pth", required=True)
    ap.add_argument("--index", default="", help="Path or glob to .index; may be empty")
    ap.add_argument("--applio-root", default=r"E:\GAME\GTA6\_downloads\applio-src\Applio-3.7.2")
    ap.add_argument("--pitch", type=int, default=0, help="Semitone shift (0 = keep pitch)")
    ap.add_argument("--f0", default="rmvpe", choices=["rmvpe", "fcpe", "harvest", "crepe"])
    ap.add_argument("--index-rate", type=float, default=0.5)
    ap.add_argument("--protect", type=float, default=0.33)
    ap.add_argument("--volume-envelope", type=float, default=1.0)
    ap.add_argument("--embedder", default="contentvec")
    ap.add_argument("--gpu", type=int, default=0, help="-1 for CPU")
    ap.add_argument("--no-half", action="store_true")
    ap.add_argument("--pad-to-source", default="true",
                    help="true: force output frame count == input frame count")
    ap.add_argument("--mode", default="inline", choices=["inline", "cli"])
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    a.pad_to_source = str(a.pad_to_source).lower() in ("1", "true", "yes", "y")
    if a.index and "*" in a.index:
        hits = glob.glob(a.index)
        a.index = sorted(hits)[0] if hits else ""
    # Resolve before chdir into the Applio tree in convert_inline().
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
    print(f"Converting {len(files)} files\n  in : {a.input}\n  out: {a.output}")

    if a.mode == "cli":
        # Delegate to Applio's batch_infer (one call for the whole tree).
        import subprocess
        py = sys.executable
        cmd = [py, os.path.join(a.applio_root, "core.py"), "batch_infer",
               "--input-folder", a.input, "--output-folder", a.output,
               "--pth-path", a.pth, "--index-path", a.index,
               "--pitch", str(a.pitch), "--f0-method", a.f0,
               "--index-rate", str(a.index_rate), "--protect", str(a.protect),
               "--export-format", "WAV"]
        print(" ".join(cmd))
        t0 = time.time()
        r = subprocess.run(cmd, cwd=a.applio_root)
        print(f"exit={r.returncode} in {time.time()-t0:.1f}s")
        return r.returncode

    rows, elapsed, src_sec = convert_inline(files, a.output, a.input, a)
    ok = [r for r in rows if r.get("ok")]
    bad = [r for r in rows if not r.get("ok")]
    drift = [r for r in ok if r["drift"] != 0]

    report = {
        "input": a.input, "output": a.output, "pth": a.pth, "index": a.index,
        "params": {"pitch": a.pitch, "f0": a.f0, "index_rate": a.index_rate,
                   "protect": a.protect, "pad_to_source": a.pad_to_source},
        "files": len(files), "ok": len(ok), "failed": len(bad),
        "audio_minutes": round(src_sec / 60, 3),
        "wall_seconds": round(elapsed, 2),
        "realtime_factor": round(src_sec / elapsed, 3) if elapsed else None,
        "audio_min_per_wall_min": round((src_sec / 60) / (elapsed / 60), 3) if elapsed else None,
        "frame_drift_count": len(drift),
        "failures": bad[:50],
        "rows": rows,
    }
    os.makedirs(a.output, exist_ok=True)
    with open(os.path.join(a.output, "_convert_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nDone: {len(ok)}/{len(files)} ok, {len(bad)} failed")
    print(f"  audio {src_sec/60:.2f} min in {elapsed/60:.2f} wall min "
          f"= {src_sec/elapsed:.2f}x realtime")
    print(f"  frame drift: {len(drift)} file(s)")
    print(f"  report: {os.path.join(a.output, '_convert_report.json')}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
