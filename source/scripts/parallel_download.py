#!/usr/bin/env python
"""Parallel HTTP range downloader.

Why this exists: on this machine single-connection downloads from GitHub
release assets / gyan.dev stall or get truncated mid-stream (~20-40 KB/s and
connections dropping). Splitting the file into ranges and fetching them
concurrently multiplies throughput and makes truncation recoverable, because
each chunk is verified by its own byte range and retried independently.

Usage:
  python parallel_download.py URL OUTFILE [--conns 16] [--retries 6]

Exit code 0 only if every byte of the expected size landed.
"""
import argparse
import concurrent.futures as cf
import os
import random
import sys
import time
import urllib.error
import urllib.request


def resolve_final_url(url, retries=6):
    """Follow redirects once so range requests hit the real blob host.

    hf-mirror/HuggingFace serve a tiny LFS pointer for the repo path and
    redirect to a CDN for the blob. If we range-request the repo path we can
    receive pointer bytes instead of file bytes, so resolve first.
    """
    for i in range(retries):
        try:
            req = urllib.request.Request(url, method="HEAD")
            req.add_header("User-Agent", "Mozilla/5.0 parallel_download")
            with urllib.request.urlopen(req, timeout=60) as r:
                final = r.geturl()
                linked = r.headers.get("X-Linked-Size")
                if linked and linked.isdigit():
                    return final, int(linked)
                return final, None
        except Exception as e:  # noqa: BLE001
            print(f"[resolve] attempt {i+1}: {e}", file=sys.stderr)
            time.sleep(2 + i)
    return url, None


def head_size(url, retries=6):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, method="GET")
            req.add_header("Range", "bytes=0-0")
            req.add_header("User-Agent", "Mozilla/5.0 parallel_download")
            with urllib.request.urlopen(req, timeout=60) as r:
                # HuggingFace-style LFS endpoints answer the *pointer* file for
                # a range request but advertise the real blob in X-Linked-Size.
                linked = r.headers.get("X-Linked-Size")
                if linked and linked.isdigit() and int(linked) > 0:
                    return int(linked)
                cr = r.headers.get("Content-Range")
                if cr and "/" in cr:
                    return int(cr.split("/")[-1])
                cl = r.headers.get("Content-Length")
                if cl:
                    return int(cl)
        except Exception as e:  # noqa: BLE001
            print(f"[head] attempt {i+1}: {e}", file=sys.stderr)
            time.sleep(2 + i)
    raise RuntimeError("could not determine size")


def fetch_range(url, start, end, path, retries=6):
    """Download url[start:end] inclusive into path. Returns bytes written."""
    want = end - start + 1
    for attempt in range(retries):
        try:
            have = os.path.getsize(path) if os.path.exists(path) else 0
            if have == want:
                return want
            if have > want:
                os.remove(path)
                have = 0
            req = urllib.request.Request(url)
            req.add_header("Range", f"bytes={start + have}-{end}")
            req.add_header("User-Agent", "Mozilla/5.0 parallel_download")
            with urllib.request.urlopen(req, timeout=120) as r:
                mode = "ab" if have else "wb"
                with open(path, mode) as f:
                    while True:
                        block = r.read(1 << 16)
                        if not block:
                            break
                        f.write(block)
            if os.path.getsize(path) == want:
                return want
        except Exception as e:  # noqa: BLE001
            print(f"[chunk {start}-{end}] attempt {attempt+1}: {e}", file=sys.stderr)
            time.sleep(1.5 * (attempt + 1) + random.random())
    raise RuntimeError(f"chunk {start}-{end} failed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("--conns", type=int, default=16)
    ap.add_argument("--retries", type=int, default=6)
    ap.add_argument("--chunk-mb", type=int, default=8)
    a = ap.parse_args()

    size = head_size(a.url, a.retries)
    if size is None:
        raise RuntimeError("could not determine size")
    chunk = a.chunk_mb * 1024 * 1024
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tmpd = out + ".parts"
    os.makedirs(tmpd, exist_ok=True)
    print(f"size={size} chunk={chunk} conns={a.conns} -> {out}")

    ranges = [(i, min(i + chunk - 1, size - 1)) for i in range(0, size, chunk)]
    t0 = time.time()
    done = 0
    with cf.ThreadPoolExecutor(max_workers=a.conns) as ex:
        futs = {
            ex.submit(fetch_range, a.url, s, e, os.path.join(tmpd, f"{s:012d}"), a.retries): (s, e)
            for s, e in ranges
        }
        for fut in cf.as_completed(futs):
            done += fut.result()
            el = time.time() - t0
            print(f"  {done/1e6:.1f}/{size/1e6:.1f} MB  {done/1e6/max(el,0.01):.2f} MB/s", flush=True)

    # stitch
    with open(out, "wb") as w:
        for s, _ in ranges:
            with open(os.path.join(tmpd, f"{s:012d}"), "rb") as r:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    w.write(b)
    got = os.path.getsize(out)
    if got != size:
        print(f"MISMATCH {got} != {size}", file=sys.stderr)
        return 1
    for s, _ in ranges:
        os.remove(os.path.join(tmpd, f"{s:012d}"))
    os.rmdir(tmpd)
    print(f"OK {got} bytes in {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
