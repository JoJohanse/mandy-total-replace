import glob, os, wave
import numpy as np
import sys
sys.path.insert(0, os.path.join("tools", "audio"))
from eval_conversion import f0_median  # noqa: E402


def stats(files, label):
    vals = []
    for p in files[:300]:
        with wave.open(p, "rb") as w:
            rate = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            x = x.reshape(-1, w.getnchannels()).mean(axis=1)
        f = f0_median(x, rate)
        if not np.isnan(f):
            vals.append(f)
    vals = np.array(vals)
    med = float(np.median(vals)) if len(vals) else float("nan")
    print(f"{label}: {len(vals)} voiced clips, median f0 {med:.1f} Hz")
    return med


mandy = glob.glob("work/audio/wav/mandy/**/*.wav", recursive=True)
lucia = glob.glob("work/audio/wav/lucia/**/*.wav", recursive=True)
story = glob.glob("work/audio/wav/lucia_story/**/*.wav", recursive=True)[:400]
m = stats(mandy, "Mandy (training set)")
l = stats(lucia, "Lucia VOFX")
s = stats(story, "Lucia story (sample)")
if m == m and l == l and m > 0 and l > 0:
    print(f"pitch delta Lucia->Mandy (VOFX): {12*np.log2(m/l):+.2f} semitones")
if m == m and s == s and m > 0 and s > 0:
    print(f"pitch delta Lucia->Mandy (story): {12*np.log2(m/s):+.2f} semitones")
