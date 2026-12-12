#!/usr/bin/env python3
"""Queue: convert the 23,622 NEW Lucia streams with the current mandy3 model.

Waits until no Applio/ReactWorkerGPU training process is using the GPU, then runs
convert_banks_concat.py on work/audio/streams_lucia_extra.csv into a NEW output dir
(work/converted/lucia_extra), with the exact same settings as the shipped model:
  --pth voice/models/mandy3/mandy3_final.pth
  --clarity-mode presence --presence-db 9 --index-rate 0 --protect 0.5
  --model-sr 40000 --f0 rmvpe --pitch 0 --chunk-minutes 8

After conversion, writes a report and exits. Does NOT rebuild archives.
"""
import os
import subprocess
import sys
import time

ROOT = r"E:\GAME\GTA6\mandy-totalReplace"
PY = r"C:\ProgramData\miniconda3\python.exe"  # orchestrator only (numpy/av); RVC subprocess uses --python below
RVC_PY = r"C:\Users\Johnn\.conda\envs\mandy-rvc\python.exe"  # has soxr + torch + Applio deps
MANIFEST = os.path.join(ROOT, "work", "audio", "streams_lucia_extra.csv")
SRCROOT = os.path.join(ROOT, "work", "audio", "wav_lucia_all")
OUT = os.path.join(ROOT, "work", "converted", "lucia_extra")
PTH = os.path.join(ROOT, "voice", "models", "mandy4", "mandy4_final.pth")  # chosen by user A/B (v4)
SCRIPT = os.path.join(ROOT, "voice", "scripts", "convert_banks_concat.py")
REPORT = os.path.join(ROOT, "work", "converted", "report_lucia_extra.json")
LOG = os.path.join(ROOT, "work", "convert_lucia_extra.log")


def gpu_busy():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=process_name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        ).stdout.lower()
    except Exception:
        return False
    # Training/inference processes that use the GPU heavily
    return any(k in out for k in ("python.exe", "applio", "rvc", "reactworkergpu"))


def main():
    print(f"[{time.strftime('%H:%M:%S')}] waiting for GPU to be free...", flush=True)
    waited = 0
    while gpu_busy():
        time.sleep(30)
        waited += 30
        if waited % 300 == 0:
            print(f"[{time.strftime('%H:%M:%S')}] still waiting ({waited}s)...", flush=True)
    print(f"[{time.strftime('%H:%M:%S')}] GPU free, starting conversion", flush=True)

    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    cmd = [
        PY, "-P", SCRIPT,
        "--manifest", MANIFEST,
        "--source-root", SRCROOT,
        "--output-root", OUT,
        "--pth", PTH,
        "--python", RVC_PY,
        "--clarity", "on",
        "--clarity-mode", "presence",
        "--presence-db", "9",
        "--index-rate", "0",
        "--protect", "0.5",
        "--model-sr", "40000",
        "--f0", "rmvpe",
        "--pitch", "0",
        "--chunk-minutes", "8",
        "--report", REPORT,
    ]
    print("+ " + " ".join(cmd), flush=True)
    with open(LOG, "w", encoding="utf-8") as f:
        rc = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
    print(f"[{time.strftime('%H:%M:%S')}] conversion exit {rc}; log={LOG} report={REPORT}", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
