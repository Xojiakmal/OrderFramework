#!/bin/sh
# Hujjatdagi `raven` namunalari, examples, shablon va new.sh: sh tests/docs.sh
# `import` siz namuna `b` (bot) va `c` (handler konteksti) bor funksiya ichida tekshiriladi.
cd "$(dirname "$0")/.." || exit 1
root=$PWD
RAVEN=${RAVEN:-raven}
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/p/vendor" && cp -R order "$T/p/vendor/order"
awk -v dir="$T/p" '
    FNR == 1 { f = "" }
    /^```raven$/ { n++; f = dir "/doc_" n ".rv"; print FILENAME ":" FNR > (dir "/doc_" n ".at"); next }
    /^```/ { if (f) close(f); f = "" }
    f { print > f }
' README.md docs/*.md

one() {
    m=${1%.rv}
    main=$1
    if ! grep -q '^import ' "$1"; then
        main=run_$m.rv
        {
            for x in api bot client env i18n menu; do
                if [ $x = bot ] || grep -q "\b$x\." "$1"; then echo "import order/$x"; fi
            done
            echo "fn doc(inout b: bot.Bot[int], c: bot.Ctx[int]) -> Result[void] {"
            cat "$1"
            echo "return ok()"; echo "}"; echo "fn main() {}"
        } > "$main"
        style=ok
    else
        style=$("$RAVEN" fmt --check "$1" 2>&1) && style=ok
        if ! grep -q '^fn main' "$1"; then main=run_$m.rv; printf 'import %s\n\nfn main() {}\n' "$m" > "$main"; fi
    fi
    if [ "$style" = ok ] && "$RAVEN" check "$main" > "$m.log" 2>&1 && { ! grep -q '^test "' "$1" || "$RAVEN" test "$1" > "$m.log" 2>&1; }; then echo "+ $(cat "$m.at")"; else
        echo "- $(cat "$m.at")"; echo "$style"; cat "$m.log"; echo x >> "$T/bad"
    fi
}
example() {
    if "$RAVEN" build "examples/$1/main.rv" -o "$T/$1" > "$T/$1.log" 2>&1 && { [ "$1" = echo ] || "$RAVEN" test "examples/$1/main.rv" > "$T/$1.log" 2>&1; }; then echo "+ examples/$1"; else
        echo "- examples/$1"; cat "$T/$1.log"; echo x >> "$T/bad"
    fi
}
# Shart ichida `set -e` ishlamaydi, shuning uchun har qadam o'zi tekshiriladi.
must() { "$@" || { echo "bajarilmadi: $*"; exit 1; }; }
never() { if "$@"; then echo "xato bo'lishi kerak edi: $*"; exit 1; fi; }
fresh() {
    my="$T/yangi bot"
    must sh new.sh "$my"
    must cd "$my"
    must [ "$(stat -c %a .env)" = 600 ]
    never sh "$root/new.sh" "$my"
    never sh "$root/new.sh" --update "$T"
    "$RAVEN" test main.rv > test.log 2>&1 &
    tests=$!
    must "$RAVEN" build main.rv -o bot
    wait $tests || { cat test.log; exit 1; }
    # Token yo'q: sababi aytiladi.
    never env -u BOT_TOKEN ./bot 2> why
    must grep -q "BOT_TOKEN yo'q" why
    echo "// meniki" >> vendor/order/menu.rv
    must sh "$root/new.sh" --update "$my"
    must diff -r "$root/order" vendor/order
    must grep -q "// meniki" vendor/.order-*/menu.rv
}

"$RAVEN" fmt --check order tests examples/echo examples/registration examples/shop examples/reminder template bench/order || echo x >> "$T/bad"
cd "$T/p" || exit 1
for f in doc_*.rv; do one "$f" & done
cd "$root" || exit 1
for e in echo registration shop reminder; do example $e & done
{ if (fresh) > "$T/fresh" 2>&1; then echo "+ new.sh"; else echo "- new.sh"; cat "$T/fresh"; echo x >> "$T/bad"; fi; } &
wait
[ ! -f "$T/bad" ]
