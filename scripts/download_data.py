"""Download the YouNiverse files we use (CC BY 4.0, doi:10.5281/zenodo.4650046).

The video file is 13.6 GB, sorted by channel ID (an arbitrary hash), so its first 3 GB is an
effectively random sample of channels. We fetch only that prefix, as six resumable 500 MB pieces.
"""
import os, sys, time, hashlib, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://zenodo.org/records/4650046/files/{}?download=1"
RAW = Path(os.environ.get("ENCODE_DATA", Path.home() / "encode-data")) / "raw"
SEG, NSEG = 500_000_000, 6
WHOLE = {  # name: (bytes, md5 published by Zenodo or None)
    "df_channels_en.tsv.gz": None,
    "df_timeseries_en.tsv.gz": None,
}


def fetch(url, path, start, end):
    """Resumable download of bytes [start, end] into path."""
    want = end - start + 1
    for attempt in range(60):
        have = path.stat().st_size if path.exists() else 0
        if have == want:
            return
        if have > want:
            raise RuntimeError(f"{path} is larger than expected")
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start + have}-{end}"})
            with urllib.request.urlopen(req, timeout=60) as r, open(path, "ab") as f:
                if r.status != 206:
                    raise RuntimeError(f"server ignored the range request ({r.status})")
                while chunk := r.read(1 << 20):
                    f.write(chunk)
        except OSError as e:
            print("retry", path.name, e, flush=True)
            time.sleep(min(60, 5 * (attempt + 1)))
    raise RuntimeError(f"gave up on {path}")


def size_of(url):
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as r:
        return int(r.headers["Content-Length"]), r.headers.get("content-md5")


def main(only=None):
    (RAW / "prefix").mkdir(parents=True, exist_ok=True)
    jobs = []
    if only != "videos":
        for name in WHOLE:
            n, _ = size_of(BASE.format(name))
            jobs.append((BASE.format(name), RAW / name, 0, n - 1))
    if only != "tables":
        url = BASE.format("yt_metadata_en.jsonl.gz")
        jobs += [(url, RAW / "prefix" / f"seg{i}", i * SEG, (i + 1) * SEG - 1) for i in range(NSEG)]
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda j: fetch(*j), jobs))
    for _, p, _, _ in jobs:
        h = hashlib.md5()
        with open(p, "rb") as f:
            while b := f.read(1 << 22):
                h.update(b)
        print(p.name, p.stat().st_size, h.hexdigest(), flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
