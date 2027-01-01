# Boshlash

1. Telegram'da [@BotFather](https://t.me/BotFather) ga `/newbot` yozing, u token beradi.
2. Yangi papka oching: `sh OrderFramework/new.sh bot`.
3. Tokenni `bot/.env` dagi `BOT_TOKEN=` dan keyin yozing.
4. `cd bot && raven main.rv`.

`raven run --watch main.rv` fayl saqlanganda botni qayta ishga tushiradi, `raven test main.rv` testlarni bajaradi.

| Fayl | Nima |
|---|---|
| `main.rv` | bot va uning testlari |
| `.env` | sozlamalar, git'ga tushmaydi |
| `vendor/order/` | framework nusxasi |

Order'ni yangilash: `sh OrderFramework/new.sh --update bot`. Eski nusxa `vendor/.order-...` da qoladi.

## Sozlamalar

`env.get("NOM")` avval muhit o'zgaruvchisini, keyin `.env` faylini qaraydi:

```raven
let admin = env.get_or("ADMIN", "0").to_int().or_else(0)
print(admin)
```

`bot.new` o'zi o'qiydiganlari:

| Nom | Nima |
|---|---|
| `BOT_TOKEN` | majburiy |
| `BOT_SERVER` | o'z Bot API serveringiz manzili |

## Umumiy holat

`bot.new(x)` ga berilgan qiymat hamma handler'da `c.state` bo'lib turadi: baza, sozlamalar. Kerak bo'lmasa `0` bering, tip `bot.Ctx[int]` bo'ladi.

```raven
import order/bot
import sql

struct State { db: sql.Db, admin: int }

fn count(c: bot.Ctx[State]) -> Result[void] {
    if c.user != c.state.admin { return ok() }
    let n = c.state.db.query("select count(*) as n from users", [])?
    return c.reply("{n[0]}")
}

fn main() -> Result[void] {
    var b = bot.new(State(db: sql.open("sqlite:bot.db")?, admin: 42))?
    b.command("count", count)
    return b.run()
}
```
