# Tugmalar

## Xabar ostidagi tugmalar

```raven
import order/bot
import order/menu

struct Buy { id: int, size: str }

fn show(c: bot.Ctx[int]) -> Result[void] {
    var m = menu.inline()
    m.button("Katta", "buy", Buy(id: 5, size: "L"))
    m.button("Kichik", "buy", Buy(id: 5, size: "S"))
    m.row()
    m.press("Yopish", "close")
    m.link("Sayt", "https://example.com")
    return c.reply_with("Qaysi biri?", m)
}

fn buy(c: bot.Ctx[int], b: Buy) -> Result[void] { return c.edit("Olindi: {b.id}, {b.size}") }

fn add(b: bot.Bot[int]) -> bot.Bot[int] {
    var x = b
    x.command("start", show)
    x.button("buy", buy)
    x.press("close", fn(c: bot.Ctx[int]) -> Result[void] { return c.delete() })
    return x
}
```

- Telegram tugma ma'lumotiga 64 bayt beradi. Sig'masa, `reply_with` xato qaytaradi: katta narsaning o'zini emas, raqamini bering.
- Struct o'zgargan bo'lsa, eski xabardagi tugma `b.old_button` matni bilan javob oladi.
- **Tugma ma'lumotiga ishonmang.** Uni o'zgartirilgan Telegram dasturi bilan soxtalashtirish mumkin: narx va ruxsatni har safar bazadan tekshiring.
- `c.answer` chaqirilmasa, bo'sh javob o'zi yuboriladi.

## Sahifalash

```raven
import order/bot
import order/menu

fn list(c: bot.Ctx[List[str]], t: menu.Turn) -> Result[void] {
    let p = menu.page(c.state.len, 10, t.page)
    var m = menu.inline()
    m.pages("list", p)
    return c.edit_with(c.state.slice(p.from, p.to).join("\n"), m)
}

fn add(b: bot.Bot[List[str]]) -> bot.Bot[List[str]] {
    var x = b
    x.button("list", list)
    return x
}
```

## Klaviatura o'rnidagi tugmalar

Bosilganda matni oddiy xabar bo'lib keladi, `b.text(matn, f)` bilan ushlanadi.

```raven
var m = menu.keys()
m.text("Savat")
m.row()
m.contact("Raqamni yuborish")
m.location("Joylashuvni yuborish")
m.once()
m.hint("Tanlang")
c.reply_with("Menyu", m)?
c.reply_with("Menyu yopildi", menu.remove())?
```

Kontakt boshqa odamniki bo'lishi mumkin: `contact.user_id` ni `c.user` bilan solishtiring ([namuna](../examples/registration/main.rv)).

Boshqa turdagi tugma: `m.raw(...)` ga Telegram hujjatidagi JSON beriladi.
