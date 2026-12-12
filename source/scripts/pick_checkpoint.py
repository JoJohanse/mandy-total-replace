#!/usr/bin/env python
"""Sweep RVC checkpoints and pick the best one by objective metrics.

Why: on small datasets RVC overfits. The final checkpoint is frequently worse
than an earlier one (measured here: epoch 150 was worse than epoch 50 on the
same clips). Choosing by "last epoch wins" is wrong; choose by measurement.

For each G_<step>.pth in a model folder it:
  1. builds an inference model with make_infer_model-style extract_model
  2. converts a small fixed set of source clips
  3. scores them with eval_conversion.py (timbre / f0 / envelope)
  4. prints a table and copies the winner to <name>_final.pth

Scoring: we want timbre correlation LOW (voice actually changed) while
|f0| shift stays < 1 semitone and envelope correlation stays > 0.9. The score
reward below is exactly that trade-off; it is a heuristic, not a truth.

Usage:
  python pick_checkpoint.py --model-dir voice/models/mandy2 \
      --sources voice/smoke-test/src --work voice/smoke-test/sweep \
      --name mandy2
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np

EVAL = r"E:\GAME\GTA6\mandy-totalReplace\tools\audio\eval_conversion.py"


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def build_infer_model(ckpt, config, out, name, epoch, step, applio_root):
    """Use Applio's own extract_model so the artifact matches training output."""
    code = (
        "import sys, json;"
        f"sys.path.insert(0, r'{applio_root}');"
        "import torch;"
        "from rvc.train.process.extract_model import extract_model;"
        f"ck=torch.load(r'{ckpt}', map_location='cpu', weights_only=False);"
        "sd=ck['model'] if 'model' in ck else ck;"
        f"cfg=json.load(open(r'{config}', encoding='utf-8'));"
        f"print('saved', extract_model(ckpt=sd, sr=cfg['data']['sample_rate'],"
        f" name='{name}', model_path=r'{out}', epoch={epoch}, step={step},"
        f" hps=cfg, vocoder=cfg.get('vocoder','HiFi-GAN')))"
    )
    return sh([sys.executable, "-I", "-c", code])


def convert_batch(conv_script, src, dst, pth, applio_root, python_exe):
    return sh([python_exe, "-I", conv_script, "--input", src, "--output", dst,
               "--pth", pth, "--index", "", "--pitch", "0", "--f0", "rmvpe",
               "--applio-root", applio_root])


def score(src, conv):
    r = sh([sys.executable, "-I", EVAL, "--source", src, "--converted", conv, "--limit", "200"])
    txt = r.stdout + r.stderr
    out = {"timbre": None, "f0": None, "env": None, "raw": txt.strip()}
    for line in txt.splitlines():
        if "timbre" in line and "correlation" in line:
            m = re.search(r"median ([0-9.]+)", line)
            if m:
                out["timbre"] = float(m.group(1))
        elif "semitone" in line:
            m = re.search(r"median ([0-9.]+) semitones", line)
            if m:
                out["f0"] = float(m.group(1))
        elif "energy envelope" in line:
            m = re.search(r"median ([0-9.]+)", line)
            if m:
                out["env"] = float(m.group(1))
        elif "pairs:" in line:
            out["pairs"] = line.strip()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--sources", required=True, help="Folder of source WAVs to test on")
    ap.add_argument("--work", required=True)
    ap.add_argument("--name", required=True, help="Model name, e.g. mandy2")
    ap.add_argument("--applio-root", default=r"E:\GAME\GTA6\_downloads\applio-src\Applio-3.7.2")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--conv-script",
                    default=r"E:\GAME\GTA6\mandy-totalReplace\voice\scripts\convert_tree.py")
    ap.add_argument("--limit-ckpts", type=int, default=0)
    a = ap.parse_args()

    model_dir = os.path.abspath(a.model_dir)
    config = os.path.join(model_dir, "config.json")
    if not os.path.isfile(config):
        print(f"missing {config}", file=sys.stderr)
        return 2
    os.makedirs(a.work, exist_ok=True)

    ckpts = sorted(glob.glob(os.path.join(model_dir, "G_*.pth")),
                   key=lambda p: int(re.search(r"G_(\d+)\.pth", p).group(1)))
    if a.limit_ckpts:
        ckpts = ckpts[-a.limit_ckpts:]
    if not ckpts:
        print("no G_*.pth checkpoints found", file=sys.stderr)
        return 2

    results = []
    for ck in ckpts:
        step = int(re.search(r"G_(\d+)\.pth", ck).group(1))
        tag = f"s{step}"
        pth = os.path.join(a.work, f"{a.name}_{tag}.pth")
        print(f"\n=== {os.path.basename(ck)} (step {step}) ===", flush=True)
        r = build_infer_model(ck, config, pth, a.name, 0, step, a.applio_root)
        if not os.path.isfile(pth):
            print("  build failed:", (r.stdout + r.stderr)[-300:], flush=True)
            continue
        out = os.path.join(a.work, f"out_{tag}")
        conv = convert_batch(a.conv_script, os.path.abspath(a.sources), out, pth,
                             a.applio_root, a.python)
        if not os.path.isdir(out):
            print("  convert failed:", (conv.stdout + conv.stderr)[-300:], flush=True)
            continue
        s = score(os.path.abspath(a.sources), out)
        # heuristic: reward timbre change, penalise pitch drift / bad envelope
        if s["timbre"] is None:
            print("  eval failed:", s["raw"][-300:], flush=True)
            continue
        pen = max(0.0, (s["f0"] or 0) - 1.0) * 0.15
        env_pen = max(0.0, 0.90 - (s["env"] or 0)) * 2.0
        s["score"] = round((1.0 - s["timbre"]) - pen - env_pen, 4)
        s["step"] = step
        s["pth"] = pth
        results.append(s)
        print(f"  timbre={s['timbre']:.3f} f0={s['f0']:.2f}st env={s['env']:.3f}"
              f" score={s['score']:.4f}", flush=True)

    if not results:
        return 2
    results.sort(key=lambda x: x["score"], reverse=True)
    print("\n=== ranking (higher score = better) ===")
    print(f"{'step':>6} {'timbre':>7} {'f0_st':>6} {'env':>6} {'score':>7}")
    for r in results:
        print(f"{r['step']:>6} {r['timbre']:>7.3f} {r['f0']:>6.2f} {r['env']:>6.3f} {r['score']:>7.4f}")

    best = results[0]
    final = os.path.join(model_dir, f"{a.name}_final.pth")
    shutil.copy2(best["pth"], final)
    print(f"\nWINNER: step {best['step']} -> {final}")
    with open(os.path.join(a.work, "sweep_report.json"), "w", encoding="utf-8") as f:
        json.dump({"winner": best, "all": results}, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
