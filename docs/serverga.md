# Serverga qo'yish

`raven build main.rv -o bot` bitta dastur yasaydi. Serverga u va `.env` (bo'lsa `lang/`) ko'chiriladi, Raven kerak emas. Tizimda `libcurl`, bazaga qarab SQLite, `libpq` yoki `libmariadb` bo'lsin. Serverdagi tizim siz yig'gan tizimdan eski bo'lsa (glibc), shu tizimning o'zida yoki Docker'da yig'ing.

`/etc/systemd/system/bot.service`:

```ini
[Unit]
After=network-online.target
Wants=network-online.target

[Service]
User=bot
WorkingDirectory=/srv/bot
ExecStart=/srv/bot/bot
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Yoqish: `systemctl enable --now bot`. To'xtatilganda (SIGTERM) boshlangan ishlar tugatiladi. Bitta token bilan bir vaqtda faqat bitta bot ishlaydi.

Dastur birdan o'lsa (`kill -9`, tok o'chishi), shu onda ishlanayotgan xabarlar yo'qolishi mumkin. Kechiktirilgan ishlar va ommaviy xabar bazadan davom etadi.

## Webhook

Polling'ga ochiq port va domen kerak emas, ko'p botga u yetadi. Webhook uchun HTTPS'ni Caddy yoki nginx beradi:

```raven
import order/bot
import order/webhook

fn main() -> Result[void] {
    var b = bot.new(0)?
    b.otherwise(fn(c: bot.Ctx[int]) -> Result[void] { return c.reply(c.text) })
    return webhook.run(b, "https://bot.example.com/tg", "127.0.0.1:8080")
}
```

```
bot.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Manzil Telegram'ga o'zi aytiladi, begona so'rovlar maxfiy token bilan rad etiladi. Telegram faqat 443, 80, 88 va 8443 portlarga yuboradi. Navbat to'lsa, 503 qaytadi va Telegram keyinroq qayta yuboradi. 200 xabar navbatga olingani: dastur birdan o'lsa, navbatdagilar yo'qoladi.

## `web` ilovasi ichida

```raven
import order/bot
import web

struct State { hook: bot.Hook }

fn main() -> Result[void] {
    var b = bot.new(0)?
    b.otherwise(fn(c: bot.Ctx[int]) -> Result[void] { return c.reply(c.text) })
    let hook = b.hook()
    var app = web.app(State(hook: hook))
    app.post("/tg", fn(r: web.Req, s: State) -> Result[web.Reply] { return web.text(s.hook.receive(r.headers, r.body), "") })
    // Manzil bo'sh bo'lsa, polling ishlaydi: o'z kompyuteringizda sinash uchun.
    b.start(hook, "https://example.com/tg")?
    app.run(8000)?
    return hook.stop()
}
```

Astra'da ham shunday: `a.route("POST", "/tg", ...)` ichida `hook.receive(c.req.headers, c.req.body)`, `b.start` esa `a.command("serve", ...)` ichida `a.serve()` dan oldin ([namuna](../tests/live/astra.rv)).

## Yuklama

64 ishchi va 50 ms javob vaqtida bot soniyasiga ko'pi bilan 1 280 ta javob yuboradi. Ko'proq kerak bo'lsa, `b.workers` ni oshiring. Navbat hajmi `b.queue` da.
