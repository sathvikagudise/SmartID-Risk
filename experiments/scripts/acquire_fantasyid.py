"""
FantasyID downloader (resumable + checksum-verified).

License: CC-BY-4.0 (verified open-access; DOI 10.34777/c966-nn94, Zenodo 17063366).
Source record: https://zenodo.org/api/records/17063366/files/FantasyID.tgz/content

Rules honoured:
  - Only downloads the OPEN CC-BY-4.0 record (17063366).
  - The companion held-out eval record 'FantasyID-val' (17063494) is RESTRICTED
    and is NOT downloaded here. See docs/datasets.md.
  - Safe resume: sends Range: bytes=<have>- and REQUIRES HTTP 206 (partial).
    If the server returns 200 (full restart), it aborts to avoid corrupting the file,
    because a naive resume against a 200 response duplicates/offsets bytes.
  - Verifies the official md5 checksum before declaring success.

Usage:
    python acquire_fantasyid.py [output_path]
    (default output_path = path to data/raw/FantasyID.tgz within repo, or cwd/FantasyID.tgz)
"""
import hashlib
import os
import sys
import urllib.request
import socket

URL = "https://zenodo.org/api/records/17063366/files/FantasyID.tgz/content"
EXPECTED_SIZE = 2_554_330_167
EXPECTED_MD5 = "5a6e608762f640db026ac122b4400a72"

CHUNK = 1 << 16  # 64 KiB


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(path):
    have = os.path.getsize(path) if os.path.exists(path) else 0
    if have > 0:
        print(f"resuming from {have} bytes", flush=True)
    req = urllib.request.Request(
        URL,
        headers={"Range": f"bytes={have}-", "User-Agent": "python-urllib/acquire_fantasyid"},
    )
    resp = urllib.request.urlopen(req, timeout=120)
    status = resp.status
    print(f"HTTP {status} Content-Range={resp.headers.get('Content-Range')}", flush=True)
    # Safe-resume guard: we must get Partial Content. If the server restarted the
    # stream (200) we abort rather than append onto a mismatched base.
    if status != 206 and have > 0:
        raise SystemExit(
            "Server did not honour Range (got %s). Refusing to resume onto existing file."
            " Delete the partial file and run once from scratch, or retry later." % status
        )
    mode = "ab" if have > 0 else "wb"
    with open(path, mode) as out:
        n = 0
        while True:
            block = resp.read(CHUNK)
            if not block:
                break
            out.write(block)
            n += len(block)
    total = os.path.getsize(path)
    print(f"wrote this run: {n} bytes; file now {total} bytes (expected {EXPECTED_SIZE})", flush=True)
    if total != EXPECTED_SIZE:
        raise SystemExit(
            f"SIZE MISMATCH: {total} != {EXPECTED_SIZE}. Incomplete or corrupt - rerun to resume."
        )


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else None
    if out is None:
        repo_data = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "data", "raw",
        )
        os.makedirs(repo_data, exist_ok=True)
        out = os.path.join(repo_data, "FantasyID.tgz")
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    print("output:", out, flush=True)
    download(out)
    print("verifying md5 ...", flush=True)
    got = md5_of(out)
    print(f"md5: {got}")
    if got == EXPECTED_MD5:
        print("CHECKSUM OK")
    else:
        raise SystemExit(f"MD5 MISMATCH: {got} != {EXPECTED_MD5}. Delete and re-download cleanly.")


if __name__ == "__main__":
    main()
