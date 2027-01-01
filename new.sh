#!/bin/sh
# Yangi bot papkasini ochadi: sh new.sh ~/botlar/mening-botim
# Bor loyihadagi Order'ni yangilash: sh new.sh --update ~/botlar/mening-botim
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
update=
if [ "${1:-}" = --update ]; then update=1; shift; fi
if [ $# != 1 ] || [ -z "$1" ]; then echo "sh new.sh [--update] PAPKA" >&2; exit 2; fi
case $1 in /*) dir=$1 ;; *) dir=$PWD/$1 ;; esac

if [ -n "$update" ]; then
    old=$dir/vendor/order
    [ -f "$old/VERSION" ] && [ ! -L "$old" ] || { echo "$dir da vendor/order yo'q" >&2; exit 1; }
    was=$(cat "$old/VERSION")
    # Eski nusxa o'chirilmaydi: ichida qo'lda qilingan o'zgarish bo'lishi mumkin.
    keep=$dir/vendor/.order-$was-$(date +%Y%m%d%H%M%S)
    mv "$old" "$keep"
    cp -R "$root/order" "$old"
    echo "Yangilandi: $was -> $(cat "$old/VERSION"). Eskisi: $keep"
    exit
fi

[ ! -e "$dir" ] || { echo "$dir allaqachon bor" >&2; exit 1; }
mkdir -p "$dir/vendor"
cp -R "$root/order" "$dir/vendor/order"
cp "$root/template/main.rv" "$dir/main.rv"
cp "$root/template/gitignore" "$dir/.gitignore"
cp "$root/template/env.example" "$dir/.env.example"
(umask 077 && cp "$root/template/env.example" "$dir/.env")
echo "Tayyor: $dir
  1. @BotFather bergan tokenni $dir/.env ga yozing
  2. cd \"$dir\" && raven main.rv"
