# Handler'lar

Handler `bot.Ctx` oladi va `Result[void]` qaytaradi.

```raven
b.command("start", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply("Salom, {c.name}! {c.args}") })
b.describe("start", "Boshlash")
b.text("Savat", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply("Savat bo'sh") })
b.on("photo", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply("Rasm uchun rahmat") })
b.when(fn(c: bot.Ctx[int]) -> bool { return c.text.contains("narx") }, fn(c: bot.Ctx[int]) -> Result[void] { return c.reply("5000 so'm") })
b.otherwise(fn(c: bot.Ctx[int]) -> Result[void] { return c.reply("Tushunmadim") })
```

Shu tartibda tekshiriladi, birinchi mos kelgani ishlaydi:

| | Qachon |
|---|---|
| `command(nom, f)` | `/nom`. Undan keyingi matn `c.args` da. `describe` menyudagi izohini beradi |
| `press`, `button` | [tugma](tugmalar.md) bosilganda |
| `step` | odam [suhbat](suhbat.md) qadamida tursa |
| `text(matn, f)` | xabar aynan shu matn bo'lsa |
| `on(nima, f)` | xabarda shu narsa bo'lsa: `text`, `photo`, `document`, `contact`, `location`... yoki yangilanish turi: `inline_query`, `my_chat_member`, `pre_checkout_query`... |
| `when(shart, f)` | shart to'g'ri bo'lsa |
| `otherwise(f)` | boshqa hech biri mos kelmasa |

## `c` da nima bor

| | |
|---|---|
| `c.chat`, `c.chat_type` | chat raqami va turi: `private`, `group`, `supergroup`, `channel` |
| `c.user`, `c.name`, `c.username`, `c.lang` | yozgan odam |
| `c.text`, `c.args`, `c.message_id` | xabar |
| `c.state`, `c.me`, `c.kind` | umumiy holat, bot haqida, yangilanish turi |
| `c.message()?`, `c.update()?` | hamma maydonlari bilan |

| | |
|---|---|
| `c.reply(matn)`, `c.reply_with(matn, menyu)` | shu chatga yozadi |
| `c.send(matn, menyu)` | shunday, xabar raqamini qaytaradi |
| `c.edit(matn)`, `c.edit_with(matn, menyu)` | tugmasi bosilgan xabarni almashtiradi |
| `c.answer(matn)`, `c.alert(matn)` | bosilgan tugmaga javob: tepada yoki oynada |
| `c.delete()` | xabarni o'chiradi |
| `c.action("typing")` | "yozmoqda..." |

## Matnni bezash

`b.parse_mode = "HTML"` bo'lsa, odam yozgan matn `bot.escape` dan o'tkaziladi, aks holda `<` belgisi xabarni buzadi:

```raven
b.parse_mode = "HTML"
b.command("start", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply("<b>{bot.escape(c.name)}</b>, salom!") })
```

## Hamma xabar uchun qadam

`use` har yangilanishdan oldin va keyin ishlaydi. `next.run(c)` chaqirilmasa, handler ishlamaydi:

```raven
b.use(fn(c: bot.Ctx[int], next: bot.Next[int]) -> Result[void] {
    if c.chat_type != "private" { return ok() }
    return next.run(c)
})
```

## Xatolar

Handler xato qaytarsa yoki panic bo'lsa, faqat shu xabar to'xtaydi. `on_error` berilmasa, xato stderr'ga yoziladi:

```raven
b.on_error(fn(c: bot.Ctx[int], e: Error) -> Result[void] {
    eprint("{c.user}: {e.message}")
    return if c.chat != 0 { c.reply("Xatolik yuz berdi, keyinroq urinib ko'ring") } else { ok() }
})
```

Telegram xatosining kodi `e.code` da: 403 odam botni bloklaganini bildiradi.

## Tartib va parallellik

Bitta chatning xabarlari kelgan tartibida, bittalab ishlanadi. Har xil chatlarniki parallel, `b.workers` tagacha (odatda 64). Handler sekin bo'lsa, faqat o'sha chat kutadi. `c.state` ichidagi baza parallel ishlatiladi, oddiy o'zgaruvchida umumiy hisob yuritilmaydi.
