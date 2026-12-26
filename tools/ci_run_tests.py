#!/usr/bin/env python3
"""Run the full ZandP test suite against one compiler variant.

This is the cross-platform twin of tests/run_tests.sh, used by CI where
a POSIX shell and diff are not guaranteed (Windows). The checks are the
same: language programs compile, exit 0, and print exactly their
.expected file; error programs fail to compile with exit 1, empty
stdout, and stderr exactly matching .expected_error; runtime programs
compile, then exit 1 with stderr exactly matching .expected_error.
A matching .stdin file is fed to the program when present.

Usage: python3 tools/ci_run_tests.py dist/zandp-<variant>[.exe]
       python3 tools/ci_run_tests.py --structural dist/zandp-<variant>[.exe] ...

--structural only checks the executable format and machine type of the
given binaries. It does not run them, and its output says so.
"""

import os
import platform
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"

# No single compile or program run should take anywhere near this long.
# Without a timeout, one hanging program hangs the whole CI job and the
# per-category counts never print.
TIMEOUT_SECONDS = 30


def codesign(path):
    # Unsigned ARM64 code is killed by macOS before it starts, so the
    # generated program gets the same ad-hoc signature our installation
    # docs tell users to apply. This changes no bytes of the program.
    # Returns None on success (or when not needed), else a failure
    # detail; a codesign failure fails that one test, not the suite.
    if platform.system() != "Darwin":
        return None
    try:
        result = subprocess.run(
            ["codesign", "--force", "--sign", "-", str(path)],
            capture_output=True, timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return f"codesign timed out after {TIMEOUT_SECONDS}s"
    except OSError as exc:
        return f"codesign could not run: {exc}"
    if result.returncode != 0:
        return (f"codesign exit {result.returncode}, "
                f"stderr {result.stderr!r}")
    return None


def compile_program(compiler, src, exe):
    try:
        result = subprocess.run(
            [str(compiler)], input=src.read_bytes(), capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return None
    except OSError as exc:
        # e.g. Windows refusing to start the compiler at all. Report it
        # as this test's failure instead of crashing the whole suite.
        class Failed:
            returncode = -1
            stdout = b""
            stderr = f"compiler could not run: {exc}".encode()
        return Failed()
    exe.write_bytes(result.stdout)
    return result


def run_program(exe, stdin_file):
    data = stdin_file.read_bytes() if stdin_file.exists() else b""
    try:
        return subprocess.run(
            [str(exe)], input=data, capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return None
    except OSError as exc:
        # e.g. Windows WinError 193 when the generated program is not a
        # valid executable. One bad program fails one test, not the run.
        class Failed:
            returncode = -1
            stdout = b""
            stderr = f"program could not run: {exc}".encode()
        return Failed()


def run_suite(compiler):
    compiler = Path(compiler).resolve()
    if not compiler.exists():
        print(f"FAIL no compiler at {compiler}")
        return 1
    print(f"compiler: {compiler} ({compiler.stat().st_size} bytes)")
    print(f"host: {platform.system()} {platform.release()} "
          f"{platform.machine()}, python {platform.python_version()}")
    suffix = ".exe" if platform.system() == "Windows" else ""
    counts = {}
    failures = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for category in ("language", "error", "runtime"):
            passed = 0
            sources = sorted((TESTS / category).glob("*.zp"))
            for src in sources:
                name = src.stem
                exe = tmp / f"{category}-{name}{suffix}"
                built = compile_program(compiler, src, exe)
                ok = False
                detail = ""
                if built is None:
                    detail = (f"compiler timed out after "
                              f"{TIMEOUT_SECONDS}s")
                elif category == "error":
                    expected = (TESTS / category /
                                f"{name}.expected_error").read_bytes()
                    ok = (built.returncode == 1 and not built.stdout
                          and built.stderr == expected)
                    detail = f"exit {built.returncode}, stderr {built.stderr!r}"
                elif built.returncode != 0:
                    detail = (f"compiler exit {built.returncode}, "
                              f"stderr {built.stderr!r}")
                else:
                    exe.chmod(0o755)
                    sign_error = codesign(exe)
                    if sign_error is not None:
                        detail = sign_error
                    else:
                        ran = run_program(
                            exe, TESTS / category / f"{name}.stdin")
                        if ran is None:
                            detail = (f"program timed out after "
                                      f"{TIMEOUT_SECONDS}s")
                        elif category == "language":
                            expected = (TESTS / category /
                                        f"{name}.expected").read_bytes()
                            ok = ran.returncode == 0 and ran.stdout == expected
                            detail = (f"exit {ran.returncode}, "
                                      f"stdout {ran.stdout!r}, "
                                      f"stderr {ran.stderr!r}")
                        else:
                            expected = (TESTS / category /
                                        f"{name}.expected_error").read_bytes()
                            ok = ran.returncode == 1 and ran.stderr == expected
                            detail = (f"exit {ran.returncode}, "
                                      f"stderr {ran.stderr!r}")
                if ok:
                    passed += 1
                else:
                    failures.append(f"{category}/{name}: {detail}")
                    print(f"FAIL {category}/{name} ({detail})")
                    # In GitHub Actions, also emit the first few failures
                    # as annotations so they are visible on the run page
                    # without opening the job log.
                    if (os.environ.get("GITHUB_ACTIONS") == "true"
                            and len(failures) <= 10):
                        message = (f"{category}/{name}: {detail}"
                                   .replace("%", "%25")
                                   .replace("\r", "%0D")
                                   .replace("\n", "%0A"))
                        print(f"::error title=ZandP test failure::{message}")
            counts[category] = (passed, len(sources))
            print(f"{category}: {passed}/{len(sources)}")

    total_pass = sum(p for p, _ in counts.values())
    total = sum(t for _, t in counts.values())
    print(f"{total_pass} passed, {total - total_pass} failed, {total} total")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        level = "notice" if not failures else "error"
        print(f"::{level} title=ZandP variant result::"
              f"{total_pass}/{total} passed on {compiler.name}")
    return 0 if not failures else 1


# variant name -> (format, machine value) as stored in the file header
STRUCTURAL = {
    "zandp-linux-x86_64": ("ELF", 62),        # EM_X86_64
    "zandp-linux-arm64": ("ELF", 183),        # EM_AARCH64
    "zandp-windows-x86_64.exe": ("PE", 0x8664),
    "zandp-windows-arm64.exe": ("PE", 0xAA64),
    "zandp-macos-x86_64": ("Mach-O", 0x01000007),
    "zandp-macos-arm64": ("Mach-O", 0x0100000C),
}


def machine_of(data):
    # A truncated or malformed binary is a structural failure to report,
    # not a crash: every header read is bounds-checked by struct.error.
    try:
        if data[:4] == b"\x7fELF":
            return "ELF", struct.unpack_from("<H", data, 18)[0]
        if data[:2] == b"MZ":
            pe = struct.unpack_from("<I", data, 0x3C)[0]
            if data[pe:pe + 4] != b"PE\0\0":
                return "PE?", None
            return "PE", struct.unpack_from("<H", data, pe + 4)[0]
        if data[:4] in (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf"):
            return "Mach-O", struct.unpack_from("<I", data, 4)[0]
    except struct.error:
        return "truncated", None
    return "unknown", None


def structural(paths):
    status = 0
    for path in paths:
        path = Path(path)
        expected = STRUCTURAL.get(path.name)
        if expected is None or not path.exists():
            print(f"FAIL {path}: missing or not a known variant name")
            status = 1
            continue
        found = machine_of(path.read_bytes())
        ok = found == expected
        found_machine = (f"{found[1]:#x}" if found[1] is not None
                         else "none (malformed or unknown binary)")
        print(f"{path.name}: {path.stat().st_size} bytes, format/machine "
              f"{found[0]}/{found_machine} (expected {expected[0]}/"
              f"{expected[1]:#x}), structural check only, not run here")
        if not ok:
            status = 1
    return status


def main(argv):
    if len(argv) >= 2 and argv[1] == "--structural":
        return structural(argv[2:])
    if len(argv) == 2:
        return run_suite(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
