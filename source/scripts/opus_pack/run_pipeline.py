#!/usr/bin/env python3
"""Build the complete voice mod tree and rebuild the archives.

Steps (each is also usable separately):
  1. build_mod.py for the VOFX manifest  -> <tree>/audio.rpf/...
  2. build_mod.py for the story manifest -> <tree>/pack/story000/story000.rpf/...
  3. vicerpf mod check <game> <tree>
  4. vicerpf mod pack  <game> <tree> -o <mods>\\rpf

Converted WAVs are expected at:
  --vofx-converted   mirrored from the VOFX source WAVs   (default work/converted/lucia)
  --story-converted  mirrored from the story source WAVs  (default work/converted/lucia_story)

Usage:
    python -P run_pipeline.py --game E:/GAME/GTA6/GTA6.Xbox.v1.0.2.1-CYBERLEEK \
        --out E:/GAME/GTA6/vodka-win64/mods/rpf \
        [--tree work/modpack] [--vofx-only] [--check-only]
"""
import argparse
import csv
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build_mod.py")
VICERPF = os.path.abspath(os.path.join(HERE, "..", "vicerpf", "vicerpf.exe"))


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, text=True)


def source_root(manifest):
    rows = list(csv.DictReader(open(manifest, encoding="utf-8-sig")))
    dirs = [os.path.dirname(os.path.dirname(os.path.normpath(r["wav"]))) for r in rows if r.get("wav")]
    return os.path.commonpath(dirs) if dirs else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True, help="mods\\rpf folder")
    ap.add_argument("--tree", default=os.path.join("work", "modpack"))
    ap.add_argument("--vofx-manifest", default=os.path.join("work", "audio", "streams_lucia_vofx_final.csv"))
    ap.add_argument("--story-manifest", default=os.path.join("work", "audio", "streams_lucia_story_final.csv"))
    ap.add_argument("--vofx-converted", default=os.path.join("work", "converted", "lucia"))
    ap.add_argument("--story-converted", default=os.path.join("work", "converted", "lucia_story"))
    ap.add_argument("--vofx-only", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args(argv)

    game = os.path.abspath(args.game)
    exe = os.path.join(game, "game_scarlett_master.exe")
    os.makedirs(args.tree, exist_ok=True)

    jobs = [(args.vofx_manifest, args.vofx_converted)]
    if not args.vofx_only:
        jobs.append((args.story_manifest, args.story_converted))
    for manifest, converted in jobs:
        if not os.path.exists(manifest):
            print("missing manifest:", manifest, file=sys.stderr)
            return 1
        root = source_root(manifest)
        cmd = [sys.executable, "-P", BUILD, "--manifest", manifest, "--out", args.tree,
               "--converted", converted, "--source-root", root]
        res = run(cmd)
        if res.returncode != 0:
            print("build failed for", manifest, file=sys.stderr)
            return 1

    res = run([VICERPF, "--exe", exe, "mod", "check", game, args.tree])
    if res.returncode != 0:
        return 1
    if args.check_only:
        print("check-only: tree validated, not packing")
        return 0

    os.makedirs(args.out, exist_ok=True)
    res = run([VICERPF, "--exe", exe, "mod", "pack", game, args.tree, "-o", args.out])
    return res.returncode


if __name__ == "__main__":
    sys.exit(main())
