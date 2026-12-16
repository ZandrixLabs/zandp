#!/bin/sh
# Run the ZandP test programs against a compiler.
# Usage: run_tests.sh [compiler]   (default: ../dist/zandp-linux-x86_64-to-linux-x86_64)
#
# Each tests/language/*.zp must compile, exit 0, and print exactly its .expected
# file. Each tests/error/*.zp must fail to compile with a non-zero exit
# code and a message containing "error" on stderr.

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
compiler=${1:-"$script_dir/../dist/zandp-linux-x86_64-to-linux-x86_64"}

tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT INT TERM

pass=0
fail=0

for src in "$script_dir"/language/*.zp; do
    [ -e "$src" ] || continue
    name=$(basename "$src" .zp)
    expected="$script_dir/language/$name.expected"
    exe="$tmp/$name"
    out="$tmp/$name.out"
    err="$tmp/$name.err"

    if ! "$compiler" < "$src" > "$exe" 2> "$err"; then
        echo "FAIL $name (compiler exited non-zero)"
        cat "$err"
        fail=$((fail + 1))
        continue
    fi
    chmod +x "$exe"
    if ! "$exe" > "$out" 2> "$err"; then
        echo "FAIL $name (program exited non-zero)"
        cat "$err"
        fail=$((fail + 1))
        continue
    fi
    if diff -u "$expected" "$out" > "$tmp/$name.diff"; then
        echo "PASS $name"
        pass=$((pass + 1))
    else
        echo "FAIL $name (output differs from $name.expected)"
        cat "$tmp/$name.diff"
        fail=$((fail + 1))
    fi
done

for src in "$script_dir"/error/*.zp; do
    [ -e "$src" ] || continue
    name=$(basename "$src" .zp)
    exe="$tmp/error-$name"
    err="$tmp/error-$name.err"

    if "$compiler" < "$src" > "$exe" 2> "$err"; then
        echo "FAIL error/$name (compiler succeeded, expected failure)"
        fail=$((fail + 1))
    elif grep -q "error" "$err"; then
        echo "PASS error/$name"
        pass=$((pass + 1))
    else
        echo "FAIL error/$name (stderr does not contain \"error\")"
        cat "$err"
        fail=$((fail + 1))
    fi
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
