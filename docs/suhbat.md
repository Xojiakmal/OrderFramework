# Suhbatlar

Savol-javob qadamlarga bo'linadi. `c.go(qadam, data)` odamni qadamga o'tkazadi, keyingi xabari `b.step` dagi handler'ga `data` bilan birga keladi.

```raven
import order/bot
import sql

struct Form { name: str = "" }

fn start(c: bot.Ctx[int]) -> Result[void] {
    c.go("name", Form())?
    return c.reply("Ismingiz?")
}

fn name(c: bot.Ctx[int], f: Form) -> Result[void] {
    if c.text == "" { return c.reply("Matn yozing") }
    var x = f
    x.name = c.text
    c.go("age", x)?
    return c.reply("Yoshingiz?")
}

fn age(c: bot.Ctx[int], f: Form) -> Result[void] {
    let n = c.text.to_int().or_else(0)
    // `go` chaqirilmasa, odam shu qadamda qoladi.
    if n < 1 { return c.reply("Son yozing") }
    c.done()?
    return c.reply("{f.name}, {n} yosh")
}

fn main() -> Result[void] {
    var b = bot.new(0)?
    b.database(sql.open("sqlite:bot.db")?)?
    b.command("start", start)
    b.command("cancel", fn(c: bot.Ctx[int]) -> Result[void] {
        c.done()?
        return c.reply("Bekor qilindi")
    })
    b.step("name", name)
    b.step("age", age)
    return b.run()
}
```

- Buyruq va tugmalar qadamdan oldin tekshiriladi, shuning uchun `/cancel` doim ishlaydi.
- Ularning ichida suhbat ma'lumoti `c.form()` bilan olinadi, qadam nomi `c.step()` bilan.
- Har odamning har chatdagi suhbati alohida.
- `b.database` berilmasa, suhbat xotirada turadi va bot o'chganda yo'qoladi. Berilsa, jadvallar o'zi ochiladi.
- Dastur yangilanib, struct mos kelmay qolsa, suhbat tugatiladi va xato `on_error` ga boradi.

To'liq namuna: [ro'yxatdan o'tish](../examples/registration/main.rv).
