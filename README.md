<img src="assets/logo.png" alt="Order logotipi" width="160">

# Order

[Raven](https://github.com/Xojiakmal/RavenLanguage) tili uchun Telegram bot framework. Bot bitta mashina kodidagi faylga yig'iladi.

```raven
import order/bot
import order/menu

struct Buy { id: int }

fn start(c: bot.Ctx[int]) -> Result[void] {
    var m = menu.inline()
    m.button("Olma", "buy", Buy(id: 5))
    return c.reply_with("Salom, {c.name}!", m)
}

// Tugma ma'lumoti struct bo'lib keladi.
fn buy(c: bot.Ctx[int], b: Buy) -> Result[void] { return c.edit("Olindi: {b.id}") }

fn main() -> Result[void] {
    var b = bot.new(0)?
    b.command("start", start)
    b.button("buy", buy)
    return b.run()
}
```

## Ichida nima bor

- Bot API 10.5: 194 metodning hammasi, tiplari bilan
- Suhbatlar (FSM), tipli tugmalar, sahifalash, klaviatura
- Kechiktirilgan ishlar, jadval, ommaviy xabar: bot o'chib yonsa ham davom etadi
- SQLite, PostgreSQL, MySQL/MariaDB yoki faqat xotira
- Tarjimalar
- Polling va webhook, `web` yoki Astra ilovasiga ulash
- Bitta chat xabarlari doim tartib bilan, har xil chatlarniki parallel
- Handler'dagi xato yoki panic botni to'xtatmaydi
- Telegram'siz testlar

## Tezlik

Soxta Telegram serveri, 1 yadro, 3 o'lchov medianasi, 2027-01-01. Xabar/s:

| Sinov | Order | aiogram | PTB | grammY | Telegraf | Eng tez raqibdan |
|---|---:|---:|---:|---:|---:|---:|
| Echo | 33 373 | 1 825 | 970 | 5 441 | 7 517 | 4.4 baravar |
| 100 buyruq | 33 120 | 1 119 | 933 | 3 672 | 2 239 | 9.0 baravar |
| Suhbat | 31 145 | 1 508 | 966 | 4 972 | 6 291 | 5.0 baravar |
| Xotira, MB | 32–34 | 196–197 | 59–60 | 152–302 | 156–211 | |
| Ochilish, ms | 6–7 | 1 988–2 047 | 196–209 | 75–82 | 77–78 | |

Haqiqiy Telegram'da farq ancha kichik: u yerda vaqtni tarmoq va Telegram limitlari belgilaydi. Shartlar va takrorlash: [bench](bench/README.md).

## Boshlash

Linux va Raven kerak. `http.direct` funksiyasi bor Raven bo'lsin, eskisida Order yig'ilmaydi.

```sh
git clone https://github.com/Xojiakmal/OrderFramework.git
sh OrderFramework/new.sh bot
cd bot                 # .env ga @BotFather bergan tokenni yozing
raven main.rv
```

## Hujjat

- [Boshlash](docs/boshlash.md)
- [Handler'lar](docs/handlerlar.md)
- [Tugmalar](docs/tugmalar.md)
- [Suhbatlar](docs/suhbat.md)
- [Ishlar, jadval va ommaviy xabar](docs/fon.md)
- [Tarjimalar](docs/tillar.md)
- [Telegram metodlari va fayllar](docs/api.md)
- [Testlar](docs/test.md)
- [Serverga qo'yish](docs/serverga.md)
- Namunalar: [echo](examples/echo/main.rv), [ro'yxatdan o'tish](examples/registration/main.rv), [do'kon](examples/shop/main.rv), [eslatma](examples/reminder/main.rv)

## Holati

0.1.0. Hamma sinov soxta Telegram serverida o'tgan, haqiqiy Telegram'da hali tekshirilmagan.

## Framework'ning o'zini sinash

```sh
sh tests/run.sh      # modullar va soxta serverdagi sinov (Go va Python kerak)
sh tests/sql.sh      # PostgreSQL, MySQL va MariaDB (Docker kerak)
sh tests/docs.sh     # hujjatdagi namunalar, examples va new.sh
```
