# Tarjimalar

`lang/uz.json`:

```json
{"hi": "Salom, {name}!", "cart": {"title": "Savat"}, "apples": {"one": "{n} ta olma", "other": "{n} ta olma"}}
```

`lang/ru.json`:

```json
{"hi": "Привет, {name}!", "cart": {"title": "Корзина"}, "apples": {"one": "{n} яблоко", "few": "{n} яблока", "many": "{n} яблок", "other": "{n} яблока"}}
```

```raven
b.languages(i18n.load("lang", "uz")?)
b.command("start", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply(c.t_with("hi", {"name": c.name})) })
b.command("olma", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply(c.count("apples", 5)) })
// Klaviatura tugmasi istalgan tilda bosilganda.
b.word("cart.title", fn(c: bot.Ctx[int]) -> Result[void] { return c.reply(c.t("cart.title")) })
b.command("ru", fn(c: bot.Ctx[int]) -> Result[void] {
    let x = c.set_lang("ru")?
    return x.reply(x.t("cart.title"))
})
```

- Til odamning Telegram tilidan olinadi, `c.set_lang` tanlaganini eslab qoladi. Tarjimasi yo'q til uchun asosiysi (`uz`) ishlatiladi.
- Yetishmagan kalit va mos kelmagan `{nom}` lar bot yonayotganda aytiladi.
- `b.parse_mode` `HTML` bo'lsa, qo'yilgan qiymatlar o'zi `escape` qilinadi.
- Dastur yonida `lang/` papkasi ham serverga ko'chiriladi.
