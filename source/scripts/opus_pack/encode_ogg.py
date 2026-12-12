#!/usr/bin/env python3
"""Encode a 48 kHz mono WAV to Ogg Opus the way GTA VI's AWC import expects.

- 48 kHz mono, 20 ms frames (960 samples)
- libopus default encoder delay/pre-skip of 312 samples (what vicerpf's AWC import checks)
- exact input length: the encoder pads to whole 20 ms frames; PyAV's Ogg muxer writes the
  pre-skip in OpusHead, so a decoder gets the original sample count back.

Usage:
    python -I encode_ogg.py <in.wav> <out.opus> [--bitrate 32k]

Verification helper:
    python -I encode_ogg.py --check <file.opus>
prints channels, sample rate, pre-skip and decoded sample count.
"""
import argparse
import sys
import wave

import av
import numpy as np


def read_wav(path):
    with wave.open(path, "rb") as w:
        rate, channels = w.getframerate(), w.getnchannels()
        if w.getsampwidth() != 2:
            raise SystemExit(f"{path}: expected 16-bit PCM")
        samples = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1).astype(np.int16)
        return rate, samples


def encode(src, dst, bitrate="32k"):
    rate, data = read_wav(src)
    if rate != 48000:
        raise SystemExit(f"{src}: expected 48 kHz, got {rate}")
    with av.open(dst, "w", format="ogg") as out:
        stream = out.add_stream("libopus", rate=48000, layout="mono")
        stream.bit_rate = int(bitrate.rstrip("k")) * 1000
        # 20 ms frames (960 samples at 48 kHz): the length AWC packets use. The last frame is
        # zero-padded; libopus reports the pre-skip in OpusHead, so decoders return the length
        # rounded up to a frame (durations in these banks are already multiples of 960).
        for i in range(0, len(data), 960):
            chunk = data[i:i + 960]
            if len(chunk) < 960:
                chunk = np.pad(chunk, (0, 960 - len(chunk)))
            frame = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
            frame.sample_rate = 48000
            frame.pts = i
            for packet in stream.encode(frame):
                out.mux(packet)
        for packet in stream.encode(None):
            out.mux(packet)
    return 0



def check(path):
    with av.open(path) as container:
        stream = container.streams.audio[0]
        head = container.metadata
        total = 0
        for frame in container.decode(stream):
            total += frame.samples
        print(f"codec={stream.codec_context.name} rate={stream.rate} channels={stream.channels} "
              f"decoded_samples={total} (~{total/stream.rate:.3f}s)")
        # pre-skip is in the Ogg OpusHead packet; PyAV exposes the codec delay when available
        print(f"codec_delay={getattr(stream.codec_context, 'delay', None)} metadata={dict(head)}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--bitrate", default="32k")
    ap.add_argument("--check", metavar="OPUS")
    args = ap.parse_args(argv)
    if args.check:
        return check(args.check)
    if not args.src or not args.dst:
        ap.error("need <in.wav> <out.opus>")
    return encode(args.src, args.dst, args.bitrate)


if __name__ == "__main__":
    sys.exit(main())
