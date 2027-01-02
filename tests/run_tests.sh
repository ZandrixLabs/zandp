#!/bin/sh
# Run the ZandP test programs against a compiler.
# Usage: run_tests.sh [compiler]   (default: ../dist/zandp-linux-x86_64)
#
# Each tests/language/*.zp must compile, exit 0 (or with the code in
# its optional .expected_exit file, for exit() tests), and print
# exactly its .expected file. Each tests/runtime/*.zp must compile, then exit 1 when run
# with stderr exactly matching its .expected_error file. A matching
# .stdin file, when present, is fed to the program; otherwise the
# program reads from /dev/null, so input() sees EOF. A matching
# .args file holds command-line arguments for args(), split on
# whitespace; without one the program runs with no arguments. Each
# tests/error/*.zp must fail to compile with exit code 1,
# nothing on stdout, and stderr exactly matching its .expected_error
# file, line number included.

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
compiler=${1:-"$script_dir/../dist/zandp-linux-x86_64"}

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
    stdin_file="$script_dir/language/$name.stdin"
    [ -e "$stdin_file" ] || stdin_file=/dev/null
    expected_exit=0
    if [ -e "$script_dir/language/$name.expected_exit" ]; then
        expected_exit=$(cat "$script_dir/language/$name.expected_exit")
    fi
    prog_args=""
    if [ -e "$script_dir/language/$name.args" ]; then
        prog_args=$(cat "$script_dir/language/$name.args")
    fi
    # shellcheck disable=SC2086 # .args words are split on purpose
    "$exe" $prog_args < "$stdin_file" > "$out" 2> "$err"
    status=$?
    if [ "$status" -ne "$expected_exit" ]; then
        echo "FAIL $name (program exited $status, expected $expected_exit)"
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

    "$compiler" < "$src" > "$exe" 2> "$err"
    status=$?
    if [ "$status" -eq 0 ]; then
        echo "FAIL error/$name (compiler succeeded, expected failure)"
        fail=$((fail + 1))
    elif [ "$status" -ne 1 ]; then
        echo "FAIL error/$name (exit code $status, expected 1)"
        cat "$err"
        fail=$((fail + 1))
    elif [ -s "$exe" ]; then
        echo "FAIL error/$name (stdout not empty on error)"
        fail=$((fail + 1))
    elif diff -u "$script_dir/error/$name.expected_error" "$err" > "$tmp/error-$name.diff"; then
        echo "PASS error/$name"
        pass=$((pass + 1))
    else
        echo "FAIL error/$name (stderr differs from $name.expected_error)"
        cat "$tmp/error-$name.diff"
        fail=$((fail + 1))
    fi
done

for src in "$script_dir"/runtime/*.zp; do
    [ -e "$src" ] || continue
    name=$(basename "$src" .zp)
    exe="$tmp/runtime-$name"
    out="$tmp/runtime-$name.out"
    err="$tmp/runtime-$name.err"
    if ! "$compiler" < "$src" > "$exe" 2> "$err"; then
        echo "FAIL runtime/$name (compiler exited non-zero)"
        cat "$err"
        fail=$((fail + 1))
        continue
    fi
    chmod +x "$exe"
    stdin_file="$script_dir/runtime/$name.stdin"
    [ -e "$stdin_file" ] || stdin_file=/dev/null
    "$exe" < "$stdin_file" > "$out" 2> "$err"
    status=$?
    if [ "$status" -ne 1 ]; then
        echo "FAIL runtime/$name (exit code $status, expected 1)"
        fail=$((fail + 1))
    elif diff -u "$script_dir/runtime/$name.expected_error" "$err" > "$tmp/runtime-$name.diff"; then
        echo "PASS runtime/$name"
        pass=$((pass + 1))
    else
        echo "FAIL runtime/$name (stderr differs)"
        cat "$tmp/runtime-$name.diff"
        fail=$((fail + 1))
    fi
done

# Command line: --help/-h and --version/-V print and exit 0;
# anything else is a usage error on stderr, exit 2, no stdout.
for flag in --help -h --version -V; do
    if "$compiler" "$flag" > "$tmp/cli.out" 2> "$tmp/cli.err" && [ -s "$tmp/cli.out" ] && [ ! -s "$tmp/cli.err" ]; then
        echo "PASS cli/$flag"
        pass=$((pass + 1))
    else
        echo "FAIL cli/$flag"
        fail=$((fail + 1))
    fi
done
"$compiler" --bogus > "$tmp/cli.out" 2> "$tmp/cli.err"
status=$?
if [ "$status" -eq 2 ] && [ ! -s "$tmp/cli.out" ] && [ -s "$tmp/cli.err" ]; then
    echo "PASS cli/usage-error"
    pass=$((pass + 1))
else
    echo "FAIL cli/usage-error (exit $status)"
    fail=$((fail + 1))
fi

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
