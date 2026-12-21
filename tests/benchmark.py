"""Offline client benchmark. Run with PYTHONPATH=src python tests/benchmark.py."""
import gzip
import math
import statistics
import tempfile
import time
import timeit
import tracemalloc
from pathlib import Path

import security_master as sm

raw = {"commit": "local", **{f: Path("data", f).read_text() for f in sm.FILES}}


def measure(label, fn):
    for clock in (time.perf_counter, time.process_time):
        ms = statistics.median(timeit.repeat(fn, timer=clock, number=1, repeat=5)) * 1000
        print(f"{label} {clock.__name__} {ms:.3f} ms")


def build():
    return sm._build(raw, None, math.inf)


measure("build", build)
tracemalloc.start()
sm._snapshot = build()
print("retained, peak bytes", tracemalloc.get_traced_memory())
tracemalloc.stop()
rows = sm.securities(False)
tickers = [r["ticker"] for r in rows]
ciks = list(dict.fromkeys(r["cik"] for r in rows if r["cik"]))[:50]
measure("pinned tickers", lambda: [sm.security(t) for t in tickers])
sm._snapshot = sm._build(raw, sm._snapshot, time.time())
measure("default tickers", lambda: [sm.security(t) for t in tickers])
active = sm.securities()
measure("50 scans of one list", lambda: [[r for r in active if r["cik"] == c] for c in ciks])


def scan(cik):
    return [r for r in sm.securities() if r["cik"] == cik]


lookup = getattr(sm, "securities_for_issuer", scan)
assert all(lookup(c) == scan(c) for c in ciks)
measure("50 issuers", lambda: [lookup(c) for c in ciks])
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory, "local.json")
    sm._save(path, raw)
    assert sm._read(path) == raw
    print("cache bytes", path.stat().st_size)
    measure("cache read + build", lambda: sm._build(sm._read(path), None, math.inf))
print("raw and simulated gzip bytes", sum(len(raw[f].encode()) for f in sm.FILES),
      sum(len(gzip.compress(raw[f].encode())) for f in sm.FILES))
