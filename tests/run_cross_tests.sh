#!/bin/sh
# Cross-target tests for the 0.2.0 compiler variants in dist/.
#
# For every target, each tests/language/*.zp program must compile with the
# Linux x86-64 host variant, and each tests/error/*.zp program must be
# rejected. Programs are then run where a runner exists on this
# machine: Linux x86-64 natively, Linux ARM64 under qemu-aarch64 if
# installed, Windows under wine if installed. macOS programs are
# compile-checked only here; there is no Mac in CI for this yet, and
# we do not claim they run until somebody runs them on one.
#
# Usage: tests/run_cross_tests.sh
set -u
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root="$script_dir/.."
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT INT TERM
fail=0

for target in linux-x86_64 windows-x86_64 macos-x86_64 linux-arm64 macos-arm64; do
    compiler="$root/dist/zandp-linux-x86_64-to-$target"
    if [ ! -x "$compiler" ]; then
        echo "SKIP $target (no $compiler; run tools/make_variants.py)"
        continue
    fi
    pass=0
    total=0
    for src in "$script_dir"/language/*.zp; do
        total=$((total + 1))
        if "$compiler" < "$src" > "$tmp/prog" 2> "$tmp/err" && [ -s "$tmp/prog" ]; then
            pass=$((pass + 1))
        else
            echo "FAIL $target compile $(basename "$src")"
            cat "$tmp/err"
            fail=1
        fi
    done
    for src in "$script_dir"/error/*.zp; do
        total=$((total + 1))
        name=$(basename "$src" .zp)
        "$compiler" < "$src" > "$tmp/prog" 2> "$tmp/err"
        status=$?
        if [ "$status" -eq 1 ] && [ ! -s "$tmp/prog" ] && \
           diff -q "$script_dir/error/$name.expected_error" "$tmp/err" > /dev/null; then
            pass=$((pass + 1))
        else
            echo "FAIL $target error/$name (exit $status, stderr:)"
            cat "$tmp/err"
            fail=1
        fi
    done
    echo "$target compile/error: $pass/$total"
done

run_suite() {
    target=$1
    runner=$2
    compiler="$root/dist/zandp-linux-x86_64-to-$target"
    pass=0
    total=0
    for src in "$script_dir"/language/*.zp; do
        total=$((total + 1))
        name=$(basename "$src" .zp)
        "$compiler" < "$src" > "$tmp/prog" 2> "$tmp/err" || { echo "FAIL $target $name compile"; fail=1; continue; }
        chmod +x "$tmp/prog"
        if $runner "$tmp/prog" > "$tmp/out" 2> "$tmp/err" && diff -q "$script_dir/language/$name.expected" "$tmp/out" > /dev/null; then
            pass=$((pass + 1))
        else
            echo "FAIL $target run $name"
            cat "$tmp/err"
            fail=1
        fi
    done
    echo "$target run: $pass/$total"
}

run_suite linux-x86_64 ""
if command -v qemu-aarch64 > /dev/null 2>&1; then
    run_suite linux-arm64 "qemu-aarch64"
else
    echo "linux-arm64 run: skipped (qemu-aarch64 not installed)"
fi
if command -v wine > /dev/null 2>&1; then
    WINEDEBUG=-all run_suite windows-x86_64 "wine"
else
    echo "windows-x86_64 run: skipped (wine not installed)"
fi
echo "macos-x86_64 and macos-arm64 run: not run here (no Mac); compile-checked only"

exit $fail
