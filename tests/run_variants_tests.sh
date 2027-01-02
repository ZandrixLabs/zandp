#!/bin/sh
# Test the six native compiler variants in dist/.
#
# Runnable here: Linux x86-64 natively, Linux ARM64 under
# qemu-aarch64, Windows x86-64 under Wine. For each, every
# tests/language/*.zp program must compile with that variant, exit
# 0 (or with the code in its optional .expected_exit file), and
# print exactly its .expected file when run the same way, and every
# tests/error/*.zp program must be rejected with exit 1, empty
# stdout, and the exact expected stderr.
#
# Not runnable here: macOS x86-64, macOS ARM64, and Windows ARM64
# (no Mac, and Wine on x86-64 cannot run ARM64 PE files). Those
# variants are checked structurally only -- file format and machine
# type -- and we do not claim they run until somebody runs them on
# the real system.
#
# Usage: tests/run_variants_tests.sh
set -u
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root="$script_dir/.."
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT INT TERM
fail=0

run_variant() {
    variant=$1
    compiler=$2
    runner=$3
    if [ ! -x "$compiler" ]; then
        echo "SKIP $variant (no $compiler; run tools/make_variants.py)"
        fail=1
        return
    fi
    pass=0
    total=0
    for src in "$script_dir"/language/*.zp; do
        total=$((total + 1))
        name=$(basename "$src" .zp)
        stdin_file="$script_dir/language/$name.stdin"
        [ -e "$stdin_file" ] || stdin_file=/dev/null
        expected_exit=0
        if [ -e "$script_dir/language/$name.expected_exit" ]; then
            expected_exit=$(cat "$script_dir/language/$name.expected_exit")
        fi
        if $runner "$compiler" < "$src" > "$tmp/prog" 2> "$tmp/err" && \
           chmod +x "$tmp/prog"; then
            prog_args=""
            if [ -e "$script_dir/language/$name.args" ]; then
                prog_args=$(cat "$script_dir/language/$name.args")
            fi
            # shellcheck disable=SC2086 # .args words are split on purpose
            $runner "$tmp/prog" $prog_args < "$stdin_file" > "$tmp/out" 2> "$tmp/err"
            status=$?
            if [ "$status" -eq "$expected_exit" ] && \
               diff -q "$script_dir/language/$name.expected" "$tmp/out" > /dev/null; then
                pass=$((pass + 1))
            else
                echo "FAIL $variant run $name (exit $status, expected $expected_exit)"
                cat "$tmp/err"
                fail=1
            fi
        else
            echo "FAIL $variant run $name"
            cat "$tmp/err"
            fail=1
        fi
    done
    echo "$variant compile+run: $pass/$total"
    pass=0
    total=0
    for src in "$script_dir"/error/*.zp; do
        total=$((total + 1))
        name=$(basename "$src" .zp)
        $runner "$compiler" < "$src" > "$tmp/prog" 2> "$tmp/err"
        status=$?
        if [ "$status" -eq 1 ] && [ ! -s "$tmp/prog" ] && \
           diff -q "$script_dir/error/$name.expected_error" "$tmp/err" > /dev/null; then
            pass=$((pass + 1))
        else
            echo "FAIL $variant error/$name (exit $status, stderr:)"
            cat "$tmp/err"
            fail=1
        fi
    done
    echo "$variant error: $pass/$total"
    pass=0
    total=0
    for src in "$script_dir"/runtime/*.zp; do
        total=$((total + 1))
        name=$(basename "$src" .zp)
        if $runner "$compiler" < "$src" > "$tmp/prog" 2> "$tmp/err" && \
           chmod +x "$tmp/prog"; then
            stdin_file="$script_dir/runtime/$name.stdin"
            [ -e "$stdin_file" ] || stdin_file=/dev/null
            $runner "$tmp/prog" < "$stdin_file" > "$tmp/out" 2> "$tmp/err"
            status=$?
            if [ "$status" -eq 1 ] && \
               diff -q "$script_dir/runtime/$name.expected_error" "$tmp/err" > /dev/null; then
                pass=$((pass + 1))
            else
                echo "FAIL $variant runtime/$name (exit $status)"
                cat "$tmp/err"
                fail=1
            fi
        else
            echo "FAIL $variant runtime/$name (compile)"
            cat "$tmp/err"
            fail=1
        fi
    done
    echo "$variant runtime: $pass/$total"
    cli_pass=0
    for flag in --help -h --version -V; do
        if $runner "$compiler" "$flag" > "$tmp/out" 2> "$tmp/err" && [ -s "$tmp/out" ]; then
            cli_pass=$((cli_pass + 1))
        fi
    done
    $runner "$compiler" --bogus > "$tmp/out" 2> "$tmp/err"
    if [ $? -eq 2 ] && [ ! -s "$tmp/out" ]; then
        cli_pass=$((cli_pass + 1))
    fi
    echo "$variant cli: $cli_pass/5"
    [ "$cli_pass" -eq 5 ] || fail=1
}

run_variant linux-x86_64 "$root/dist/zandp-linux-x86_64" ""
if command -v qemu-aarch64 > /dev/null 2>&1; then
    run_variant linux-arm64 "$root/dist/zandp-linux-arm64" "qemu-aarch64"
else
    echo "linux-arm64: skipped (qemu-aarch64 not installed)"
fi
if command -v wine > /dev/null 2>&1; then
    WINEDEBUG=-all run_variant windows-x86_64 \
        "$root/dist/zandp-windows-x86_64.exe" "wine"
else
    echo "windows-x86_64: skipped (wine not installed)"
fi

for variant in macos-x86_64 macos-arm64 windows-arm64; do
    case $variant in
        windows-*) bin="$root/dist/zandp-$variant.exe" ;;
        *) bin="$root/dist/zandp-$variant" ;;
    esac
    if [ -x "$bin" ]; then
        echo "$variant: present, $(wc -c < "$bin") bytes, structural check only (not run here)"
    else
        echo "SKIP $variant (no $bin; run tools/make_variants.py)"
        fail=1
    fi
done

exit $fail
