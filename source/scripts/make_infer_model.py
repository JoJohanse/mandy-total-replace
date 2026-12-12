#!/usr/bin/env python
"""Turn a raw Applio training checkpoint (G_<step>.pth) into an inference model.

Applio's trainer saves G_/D_ checkpoints without the `config` blob; its inference pipeline
(`VoiceConverter`) expects a model file that carries `config`. `extract_model` is the same helper
the trainer calls at the end of a run, so this reproduces the official output early.

Usage:
  python make_infer_model.py --ckpt voice/models/mandy/G_1300.pth \
      --config voice/models/mandy/config.json \
      --out voice/models/mandy/mandy_e50.pth --name mandy --epoch 50 --step 1300
"""
import argparse
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="mandy")
    ap.add_argument("--epoch", type=int, default=0)
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--applio-root", default=r"E:\GAME\GTA6\_downloads\applio-src\Applio-3.7.2")
    a = ap.parse_args()

    os.chdir(a.applio_root)
    sys.path.insert(0, a.applio_root)
    import torch
    from rvc.train.utils import HParams
    from rvc.train.process.extract_model import extract_model

    cfg = json.load(open(a.config, encoding="utf-8"))
    cfg.pop("process_pids", None)
    hps = HParams(**cfg)

    raw = torch.load(a.ckpt, map_location="cpu")
    state = raw["model"] if isinstance(raw, dict) and "model" in raw else raw
    extract_model(
        ckpt=state,
        sr=cfg["data"]["sample_rate"],
        name=a.name,
        model_path=os.path.abspath(a.out),
        epoch=a.epoch or int(raw.get("epoch", 0)) if isinstance(raw, dict) else a.epoch,
        step=a.step or int(raw.get("iteration", 0)) if isinstance(raw, dict) else a.step,
        hps=hps,
        vocoder="HiFi-GAN",
    )
    print("wrote", os.path.abspath(a.out), os.path.getsize(a.out), "bytes")


if __name__ == "__main__":
    main()
