#!/usr/bin/env python3
"""Benchmarks: same algorithms, same output, median of N runs.

Algorithms: recursive fib(27) -> 196418; sum 1..20,000,000 -> 200000010000000.
Compile time and run time are reported separately. Python has no native
compile step; its py_compile time is shown and labelled as such.
Current ZandP (released 0.2.0 binary from a local checkout, if present
and executable) is included when it runs; otherwise the row says why not.
"""
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
COMPILER = os.path.join(HERE, "..", "compiler.py")
RUNS = 5
EXPECTED = {"fib": "196418\n", "sum": "200000010000000\n"}

SOURCES = {
    "proto": {
        "fib": """shape fib takes (n: whole) yields whole {
    when n < 2 { hand n }
    hand fib(n - 1) + fib(n - 2)
}
entry { show fib(27) }
""",
        "sum": """entry {
    hold total: whole be 0
    sweep i from 1 through 20000000 { grow total by i }
    show total
}
""",
    },
    "c": {
        "fib": "#include <stdio.h>\nlong fib(long n){return n<2?n:fib(n-1)+fib(n-2);}"
               "\nint main(void){printf(\"%ld\\n\",fib(27));}\n",
        "sum": "#include <stdio.h>\nint main(void){long t=0;"
               "for(long i=1;i<=20000000;i++)t+=i;printf(\"%ld\\n\",t);}\n",
    },
    "python": {
        "fib": "def fib(n):\n    return n if n < 2 else fib(n-1)+fib(n-2)\n"
               "print(fib(27))\n",
        "sum": "t=0\nfor i in range(1,20000001):\n    t+=i\nprint(t)\n",
    },
    "zandp-current": {
        "fib": "def fib(n):\n    if n < 2:\n        return n\n"
               "    return fib(n - 1) + fib(n - 2)\nprint(fib(27))\n",
        "sum": "total = 0\ni = 1\nwhile i <= 20000000:\n"
               "    total = total + i\n    i = i + 1\nprint(total)\n",
    },
}


def timed(cmd, **kw):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, **kw)
    return time.perf_counter() - t0, r


def median_time(cmd, runs=RUNS, **kw):
    times, last = [], None
    for _ in range(runs):
        dt, last = timed(cmd, **kw)
        times.append(dt)
    return statistics.median(times), last


def bench_one(kind, algo, td, current_zandp):
    ext = {"c": ".c", "python": ".py"}.get(kind, ".src")
    src = os.path.join(td, f"{kind}-{algo}{ext}")
    exe = os.path.join(td, f"{kind}-{algo}")
    with open(src, "w") as fh:
        fh.write(SOURCES[kind][algo])
    if kind == "proto":
        compile_cmd = [sys.executable, COMPILER, src, "-o", exe]
        run_cmd = [exe]
    elif kind == "c":
        compile_cmd = ["gcc", "-O2", "-o", exe, src]
        run_cmd = [exe]
    elif kind == "python":
        compile_cmd = [sys.executable, "-m", "py_compile", src]
        run_cmd = [sys.executable, src]
    else:  # current ZandP: compiler reads stdin, writes exe on stdout
        compile_cmd = None
        run_cmd = [exe]
    if kind == "zandp-current":
        if not current_zandp or not os.access(current_zandp, os.X_OK):
            return {"status": "not run: released 0.2.0 binary not found/executable"}
        times = []
        for _ in range(RUNS):
            t0 = time.perf_counter()
            with open(src, "rb") as fin, open(exe, "wb") as fout:
                r = subprocess.run([current_zandp], stdin=fin, stdout=fout,
                                   stderr=subprocess.PIPE, timeout=120)
            times.append(time.perf_counter() - t0)
            if r.returncode != 0:
                return {"status": f"compile failed rc={r.returncode}: "
                                   f"{r.stderr.decode(errors='replace')[:200]}"}
        os.chmod(exe, 0o755)
        compile_s = statistics.median(times)
    else:
        compile_s, r = median_time(compile_cmd)
        if r.returncode != 0:
            return {"status": f"compile failed: {r.stderr[:200]}"}
    run_s, r = median_time(run_cmd)
    ok = r.stdout == EXPECTED[algo]
    return {"status": "ok" if ok else f"WRONG OUTPUT {r.stdout!r}",
            "compile_s": compile_s, "run_s": run_s,
            "exe_bytes": os.path.getsize(exe) if kind != "python" else None}


def main():
    current = os.environ.get(
        "ZANDP_CURRENT",
        os.path.expanduser("~/workspace/projects/zandp/dist/"
                           "zandp-linux-x86_64-to-linux-x86_64"))
    results = {}
    with tempfile.TemporaryDirectory() as td:
        for kind in SOURCES:
            for algo in ("fib", "sum"):
                results[f"{kind}/{algo}"] = bench_one(kind, algo, td, current)
                print(kind, algo, results[f"{kind}/{algo}"], flush=True)
    meta = {"machine": platform.machine(), "system": platform.system(),
            "python": platform.python_version(), "runs_median_of": RUNS,
            "gcc": subprocess.run(["gcc", "--version"], capture_output=True,
                                  text=True).stdout.splitlines()[0],
            "current_zandp_path": current}
    out = {"meta": meta, "results": results}
    with open(os.path.join(HERE, "results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    lines = ["# Benchmarks (generated by run_benchmarks.py)", "",
             f"Machine: {meta['system']} {meta['machine']}, Python {meta['python']}, "
             f"{meta['gcc']}. Median of {RUNS} runs. Algorithms: recursive "
             "fib(27), sum 1..20,000,000. One line of output each, verified "
             "identical across implementations.", "",
             "| Implementation | Algorithm | Compile (s) | Run (s) | Binary bytes |",
             "|---|---|---:|---:|---:|"]
    labels = {"proto": "Evolution prototype (native x86-64, no libc, -O0-equivalent "
                       "stack codegen)",
              "c": "C (gcc -O2)", "python": "Python 3 (py_compile only, interpreted run)",
              "zandp-current": "Current ZandP 0.2.0 (released binary)"}
    for kind in SOURCES:
        for algo in ("fib", "sum"):
            r = results[f"{kind}/{algo}"]
            if r["status"] != "ok":
                lines.append(f"| {labels[kind]} | {algo} | — | — | {r['status']} |")
            else:
                lines.append(f"| {labels[kind]} | {algo} | {r['compile_s']:.4f} | "
                             f"{r['run_s']:.4f} | {r['exe_bytes'] or '—'} |")
    lines += ["", "Notes: prototype compile time includes Python interpreter "
              "startup plus system `as`/`ld`. Prototype codegen is unoptimised "
              "(every value through the stack), so run times are a floor for "
              "correctness work, not a performance claim. Run times include "
              "process startup. gcc -O2 may also optimise the C sum loop "
              "itself, which is part of what -O2 means and is left as-is. "
              "No numbers were adjusted; rerun "
              "`python3 benchmarks/run_benchmarks.py` to reproduce."]
    with open(os.path.join(HERE, "BENCHMARKS.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
