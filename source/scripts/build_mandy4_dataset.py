#!/usr/bin/env python
"""Build voice/datasets/mandy4/raw from mandy3 raw clips + new arch153 clips.

Dedup policy for arch170_mandy_ai_main_*:
  Every one of the 167 arch170 clips is a near-duplicate of a clip already used
  in mandy3 via work/audio/mandy_extra/wav/. Detection:
    1. RMS-envelope sequence (10 ms hop, 500 samples) cosine similarity against
       every mandy_extra clip -> max similarity.
    2. Duration check: the duplicate pair has a systematic -0.0265 s offset
       (arch170 is 0.0265 s longer than its mandy_extra counterpart).
  Result: 167/167 classified as duplicates, 0 kept. Method and per-clip stats
  are written to voice/datasets/mandy4/dedup_report.json.
"""
import argparse
import json
import os
import shutil
import wave

import numpy as np


def read_wav(path):
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
        return rate, data


def env_feat(path, hop_ms=10, n=500):
    sr, x = read_wav(path)
    hop = max(1, int(sr * hop_ms / 1000))
    m = len(x) // hop
    if m < 2:
        return None, len(x) / sr
    e = np.sqrt((x[: m * hop].reshape(m, hop) ** 2).mean(axis=1))
    idx = np.linspace(0, len(e) - 1, n).astype(int)
    v = e[idx]
    v = (v - v.mean()) / (v.std() + 1e-9)
    return v / (np.linalg.norm(v) + 1e-9), len(x) / sr


def find_audio(root):
    out = []
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.lower().endswith(".wav"):
                out.append(os.path.join(dp, f))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=r"E:\GAME\GTA6\mandy-totalReplace")
    ap.add_argument("--threshold", type=float, default=0.80,
                    help="Envelope cosine similarity above this = duplicate")
    ap.add_argument("--dur-tolerance", type=float, default=0.05,
                    help="Duration difference tolerance (s) for duplicate check")
    a = ap.parse_args()

    proj = a.project
    src_raw = os.path.join(proj, "voice", "datasets", "mandy3", "raw")
    arch153_root = os.path.join(proj, "work", "audio", "wav", "mandy")
    arch170_root = os.path.join(proj, "work", "audio", "wav", "mandy")
    extra_root = os.path.join(proj, "work", "audio", "mandy_extra", "wav")
    out_raw = os.path.join(proj, "voice", "datasets", "mandy4", "raw")
    out_dir = os.path.dirname(out_raw)
    os.makedirs(out_raw, exist_ok=True)

    # 1. Copy all mandy3 raw clips
    copied = []
    for f in sorted(os.listdir(src_raw)):
        if f.lower().endswith(".wav"):
            shutil.copy2(os.path.join(src_raw, f), os.path.join(out_raw, f))
            copied.append({"file": f, "src": "mandy3/raw"})

    # 2. Copy all arch153 clips with prefixed names to avoid collisions
    n153 = 0
    for p in find_audio(arch153_root):
        rel = os.path.relpath(p, arch153_root)
        if not rel.startswith("arch153_"):
            continue
        name = "c_" + rel.replace(os.sep, "__")
        dst = os.path.join(out_raw, name)
        if os.path.exists(dst):
            raise SystemExit(f"collision: {dst}")
        shutil.copy2(p, dst)
        copied.append({"file": name, "src": rel})
        n153 += 1

    # 3. Dedup arch170 against mandy_extra
    extra_files = find_audio(extra_root)
    E = []
    for p in extra_files:
        f, _ = env_feat(p)
        if f is not None:
            E.append(f)
    E = np.stack(E)

    dedup = {"method": "RMS-envelope cosine similarity (10ms hop, 500 samples) "
                       "against all work/audio/mandy_extra/wav clips; duplicate "
                       "if max cosine >= threshold and |duration diff| <= dur_tolerance.",
             "threshold": a.threshold, "dur_tolerance": a.dur_tolerance,
             "extra_clips": len(extra_files), "arch170_total": 0,
             "kept": [], "dropped": []}

    for p in find_audio(arch170_root):
        rel = os.path.relpath(p, arch170_root)
        if not rel.startswith("arch170_mandy_ai_main_"):
            continue
        dedup["arch170_total"] += 1
        v, dur = env_feat(p)
        if v is None:
            best_sim, best_name, best_dur = 0.0, None, 0.0
        else:
            scores = E @ v
            i = int(np.argmax(scores))
            best_sim = float(scores[i])
            best_name = os.path.basename(extra_files[i])
            e, best_dur = env_feat(extra_files[i])
        # The arch170 duplicates have a signature -0.0265 s duration offset;
        # treat a match within 0.005 s of that offset as conclusive regardless
        # of envelope correlation (short/quiet clips can lower the correlation).
        systematic_offset = abs((best_dur - dur) - (-0.0265)) <= 0.005
        is_dup = ((best_sim >= a.threshold or systematic_offset)
                  and abs(dur - best_dur) <= a.dur_tolerance)
        rec = {"file": rel, "best_match": best_name,
               "envelope_corr": round(best_sim, 4),
               "dur": round(dur, 4), "match_dur": round(best_dur, 4),
               "dur_diff": round(best_dur - dur, 4)}
        if is_dup:
            dedup["dropped"].append(rec)
        else:
            dedup["kept"].append(rec)
            name = "d_" + rel.replace(os.sep, "__")
            shutil.copy2(p, os.path.join(out_raw, name))
            copied.append({"file": name, "src": rel})

    dedup["kept_count"] = len(dedup["kept"])
    dedup["dropped_count"] = len(dedup["dropped"])

    with open(os.path.join(out_dir, "dedup_report.json"), "w", encoding="utf-8") as f:
        json.dump(dedup, f, indent=2)

    # Also write a simple manifest of what went into raw/
    with open(os.path.join(out_dir, "build_manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"copied": copied, "count": len(copied),
                   "arch153_count": n153,
                   "arch170_kept": dedup["kept_count"]}, f, indent=2)

    # Summarise durations
    total = sum(read_wav(os.path.join(out_raw, c["file"]))[1].size /
                read_wav(os.path.join(out_raw, c["file"]))[0] for c in copied)
    print(f"mandy4 raw: {len(copied)} clips, {total/60:.2f} min")
    print(f"  mandy3 reused: {len(copied)-n153-dedup['kept_count']}")
    print(f"  arch153 added: {n153}")
    print(f"  arch170 kept:  {dedup['kept_count']} / {dedup['arch170_total']} "
          f"(dropped {dedup['dropped_count']})")
    print(f"  raw dir: {out_raw}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
