# Ishlar, jadval va ommaviy xabar

Bular qayta yonishdan keyin davom etishi uchun `b.database(db)` bering ([suhbatlar](suhbat.md) bilan bitta baza).

## Kechiktirilgan ish

```raven
import order/bot

struct Remind { text: str }

fn add(b: bot.Bot[int]) -> bot.Bot[int] {
    var x = b
    x.job("remind", fn(c: bot.Ctx[int], r: Remind) -> Result[void] { return c.reply("Eslatma: {r.text}") })
    x.command("choy", fn(c: bot.Ctx[int]) -> Result[void] {
        let id = c.later(600, "remind", Remind(text: "choy"))?
        return c.reply("10 daqiqadan keyin eslataman, raqami {id}")
    })
    return x
}
```

`c.reply` ish boshlangan chatga yozadi. `c.cancel(id)` bekor qiladi. Dastur ish ustida o'lsa, ish yonganda qaytadan bajariladi, ya'ni ikki marta ishlashi mumkin.

## Jadval

```raven
b.zone = "Asia/Tashkent"
b.daily("hisobot", "09:00", fn(c: bot.Ctx[int]) -> Result[void] {
    let _ = c.api.send_message(api.SendMessage(chat_id: 42, text: "Xayrli tong"))?
    return ok()
})
b.every("tekshir", 300, fn(c: bot.Ctx[int]) -> Result[void] { return ok() })
```

Jadvalda chat yo'q, shuning uchun `c.reply` o'rniga chat raqami beriladi. Bot o'chiq paytda o'tib ketgani yonganda bir marta bajariladi.

## Ommaviy xabar

```raven
let id = c.broadcast([1, 2, 3], "Yangilik!")?
let p = c.progress(id)?
c.reply("{p.sent} / {p.total}, bloklagan {p.blocked}")?
let gone = c.blocked(id)?
print(gone)
```

- Darhol qaytadi, xabarlar orqa fonda soniyasiga `b.rate` tadan ketadi (odatda 25, Telegram'ning bepul chegarasi 30 atrofida).
- Tugma bilan: `c.broadcast_with`. Rasm va boshqalar: `c.broadcast_call(chatlar, "sendPhoto", api.SendPhoto(...))`. To'xtatish: `c.stop_broadcast(id)`.
- Har odamga ko'pi bilan bir marta yuboriladi. Dastur yoki aloqa aynan yuborish paytida uzilsa, o'sha odam `unknown` bo'lib qoladi va xabar takrorlanmaydi.
- `c.blocked(id)` botni bloklaganlarni beradi, ularni ro'yxatingizdan chiqaring.
