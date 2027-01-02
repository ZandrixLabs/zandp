#!/bin/sh
# Compile and run every program in examples/ and check its output.
# Usage: run_examples.sh [compiler] [runner]
#   compiler  default: ../dist/zandp-linux-x86_64
#   runner    optional command used to run the compiler and the
#             generated programs, e.g. wine for the Windows variant:
#             tests/run_examples.sh dist/zandp-windows-x86_64.exe wine
#
# Each examples/*.zp must compile, exit 0, and print exactly its
# .expected file. A matching .stdin file is fed to the program and
# a matching .args file holds its command-line arguments, split on
# whitespace, the same convention as tests/language. Each program
# runs in its own empty directory, so examples that write files
# (files.zp) neither depend on nor leave anything behind.
set -u

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
examples_dir="$script_dir/../examples"
compiler=${1:-"$script_dir/../dist/zandp-linux-x86_64"}
runner=${2:-}

# Resolve to absolute paths: programs run from a scratch directory.
case "$compiler" in
    /*) ;;
    *) compiler=$(CDPATH= cd -- "$(dirname -- "$compiler")" && pwd)/$(basename -- "$compiler") ;;
esac

tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT INT TERM

pass=0
fail=0

for src in "$examples_dir"/*.zp; do
    [ -e "$src" ] || continue
    name=$(basename "$src" .zp)
    expected="$examples_dir/$name.expected"
    work="$tmp/$name"
    mkdir -p "$work"
    exe="$work/$name"
    out="$work/out"
    err="$work/err"

    if [ ! -e "$expected" ]; then
        echo "FAIL $name (no $name.expected)"
        fail=$((fail + 1))
        continue
    fi
    # shellcheck disable=SC2086 # $runner is a command, split on purpose
    if ! $runner "$compiler" < "$src" > "$exe" 2> "$err"; then
        echo "FAIL $name (compiler exited non-zero)"
        cat "$err"
        fail=$((fail + 1))
        continue
    fi
    chmod +x "$exe"
    stdin_file="$examples_dir/$name.stdin"
    [ -e "$stdin_file" ] || stdin_file=/dev/null
    prog_args=""
    if [ -e "$examples_dir/$name.args" ]; then
        prog_args=$(cat "$examples_dir/$name.args")
    fi
    # shellcheck disable=SC2086 # .args words are split on purpose
    (cd "$work" && $runner "$exe" $prog_args < "$stdin_file" > "$out" 2> "$err")
    status=$?
    if [ "$status" -ne 0 ]; then
        echo "FAIL $name (program exited $status)"
        cat "$err"
        fail=$((fail + 1))
        continue
    fi
    if diff -u "$expected" "$out" > "$work/diff"; then
        pass=$((pass + 1))
    else
        echo "FAIL $name (output differs)"
        cat "$work/diff"
        fail=$((fail + 1))
    fi
done

echo "examples: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
