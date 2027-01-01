# Testlar

`test.chat` Telegram o'rnini bosadi: tarmoq, token va kutish kerak emas. Testlar `raven test main.rv` bilan ishlaydi.

```raven
import order/bot
import order/menu
import order/test

struct Buy { id: int }

fn add(b: bot.Bot[int]) -> bot.Bot[int] {
    var x = b
    x.command("start", fn(c: bot.Ctx[int]) -> Result[void] {
        var m = menu.inline()
        m.button("Olma", "buy", Buy(id: 5))
        return c.reply_with("Salom, {c.name}!", m)
    })
    x.button("buy", fn(c: bot.Ctx[int], b: Buy) -> Result[void] { return c.edit("Olindi: {b.id}") })
    return x
}

test "xarid" {
    var t = test.chat(add(bot.offline(0)))
    t.send("/start").unwrap()
    assert(t.text() == "Salom, Ali!")
    assert(t.buttons() == ["Olma"])
    t.press("Olma").unwrap()
    assert(t.text() == "Olindi: 5")
}
```

| | |
|---|---|
| `t.send(matn)`, `t.press(tugma)` | odam yozadi yoki tugmani bosadi |
| `t.send_with(...)`, `t.update(tur, ...)` | rasm, kontakt yoki istalgan yangilanish |
| `t.press_data(ma'lumot)` | eski yoki soxta tugma |
| `t.text()`, `t.texts()`, `t.buttons()` | oxirgi harakatdan keyin bot nima yozdi |
| `t.calls` | yuborilgan hamma so'rov: `method` va `body` |
| `t.skip(soniya)` | vaqtni suradi, kechiktirilgan ishlar bajariladi |
| `t.answer(metod, natija)`, `t.fail(metod, kod, matn)` | Telegram javobi yoki xatosi |
| `t.user`, `t.name`, `t.chat`, `t.type`, `t.lang` | kim va qayerda yozyapti |

Handler xato qaytarsa, `t.send` va `t.press` ham shu xatoni qaytaradi. Bazali botga `sqlite::memory:` bering.
