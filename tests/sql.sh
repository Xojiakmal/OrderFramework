#!/bin/sh
# Suhbat holati, kechiktirilgan ishlar va ommaviy xabarni PostgreSQL, MySQL va MariaDB'da sinaydi: natija SQLite'dagi bilan bir xil bo'lishi kerak.
# Docker va libpq kerak, libmariadb tizimda bo'lmasa obrazdan olinadi. Serverlar vaqtinchalik, oxirida o'chiriladi.
cd "$(dirname "$0")/.." || exit 1
T=$(mktemp -d)
id=$$
trap 'docker rm -f order-pg-$id order-my-$id order-maria-$id >/dev/null 2>&1; rm -rf "$T"' EXIT
trap 'exit 1' INT TERM
"${RAVEN:-raven}" build tests/state.rv -o "$T/state" & a=$!
"${RAVEN:-raven}" build tests/jobs.rv -o "$T/jobs" || exit 1
wait $a || exit 1

if ! ldconfig -p | grep -q libmariadb.so.3; then
    docker run --rm --entrypoint sh mariadb:lts -c 'cd /usr/lib/*/libmariadb3/plugin && tar -ch -C ../.. libmariadb.so.3 -C "$PWD" caching_sha2_password.so' | tar -x -C "$T"
    [ -s "$T/libmariadb.so.3" ] || { echo "libmariadb topilmadi"; exit 1; }
    export MARIADB_PLUGIN_DIR="$T"
    export LD_LIBRARY_PATH="$T${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

# nom, obraz, ichki port, manzil (PORT almashtiriladi), docker sozlamalari
one() {
    name=$1 image=$2 port=$3 url=$4
    shift 4
    docker run -d --name "order-$name-$id" --tmpfs /var/lib/mysql --tmpfs /var/lib/postgresql -p "127.0.0.1::$port" "$@" "$image" >/dev/null || return 1
    host=$(docker port "order-$name-$id" "$port/tcp" | sed 's/.*://')
    url=$(echo "$url" | sed "s/PORT/$host/")
    # Server o'zini sozlayotganda TCP yopiq turadi: birinchi ulanish u tayyorligini bildiradi.
    n=0 code=1
    while [ $n -lt 40 ] && [ $code != 0 ]; do
        sleep 1
        n=$((n + 1))
        SQL_URL=$url timeout 60 "$T/state" > "$T/$name" 2>&1
        code=$?
        echo "kod $code" >> "$T/$name"
        grep -q "topilmadi, uni tizimga" "$T/$name" && break
    done
    SQL_URL=$url timeout 60 "$T/jobs" > "$T/$name.jobs" 2>&1
    echo "kod $?" >> "$T/$name.jobs"
    if diff tests/state.out "$T/$name" > "$T/$name.diff" && diff tests/jobs.out "$T/$name.jobs" > "$T/$name.diff"; then echo "+ $name"; else
        echo "- $name"; head -20 "$T/$name.diff"; return 1
    fi
}

one pg postgres:18 5432 "postgres://postgres:sinov@127.0.0.1:PORT/postgres" -e POSTGRES_PASSWORD=sinov & a=$!
one my mysql:9.7 3306 "mysql://root:sinov@127.0.0.1:PORT/sinov" -e MYSQL_ROOT_PASSWORD=sinov -e MYSQL_DATABASE=sinov & b=$!
one maria mariadb:lts 3306 "mysql://root:sinov@127.0.0.1:PORT/sinov" -e MARIADB_ROOT_PASSWORD=sinov -e MARIADB_DATABASE=sinov & c=$!
code=0
for p in $a $b $c; do wait "$p" || code=1; done
exit $code
