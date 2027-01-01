#!/bin/sh
# Hamma test: sh tests/run.sh [nom...]
# RAVEN: raven dasturi. SANITIZE=1: xotira xatolari ham tekshiriladi. SAVE=1: natija yangi namuna bo'ladi.
# Nomsiz chaqirilsa, soxta Telegram serveridagi sinov ham ishlaydi (Go va Python kerak).
cd "$(dirname "$0")/.." || exit 1
export RAVEN="${RAVEN:-raven}"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
if [ $# = 0 ]; then
    live=1
    set -- $(ls tests/*.rv | sed 's|.*/||; s|\.rv$||')
fi

one() {
    if ! "$RAVEN" build ${SANITIZE:+--sanitize} "tests/$1.rv" -o "$T/$1" > "$T/$1.log" 2>&1; then
        echo "- $1 (yig'ilmadi)"; cat "$T/$1.log"; echo "$1" >> "$T/bad"; return
    fi
    # Panic ishlatgan xotirasini qaytarmaydi.
    leaks=1
    [ "$1" = bot ] && leaks=0
    ASAN_OPTIONS=detect_leaks=$leaks timeout 120 "$T/$1" > "$T/$1.got" 2>&1
    echo "kod $?" >> "$T/$1.got"
    [ -n "$SAVE" ] && cp "$T/$1.got" "tests/$1.out"
    if diff "tests/$1.out" "$T/$1.got" > "$T/$1.diff"; then echo "+ $1"; else
        echo "- $1"; head -20 "$T/$1.diff"; echo "$1" >> "$T/bad"
    fi
}
for t; do one "$t" & done
if [ -n "$live" ]; then { timeout 300 python3 tests/live/run.py || { echo "- live (kod $?, 124: vaqt tugadi)"; echo live >> "$T/bad"; }; } & fi
wait
[ ! -f "$T/bad" ]
