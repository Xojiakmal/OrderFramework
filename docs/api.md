# Telegram metodlari va fayllar

Bot API'ning hamma metodi `c.api` da (handler'dan tashqarida `b.api`), nomi kichik harf va pastki chiziq bilan, parametrlari struct:

```raven
let m = c.api.send_message(api.SendMessage(chat_id: c.chat, text: "Salom", protect_content: some(true)))?
print(m.message_id)
c.api.pin_chat_message(api.PinChatMessage(chat_id: c.chat, message_id: m.message_id))?
```

Metod va maydonlar [Telegram hujjatidagi](https://core.telegram.org/bots/api) bilan bir xil. Ixtiyoriy maydonga `some(...)` beriladi.

## Fayllar

```raven
// Yangi fayl yuklash.
let _ = c.api.attach("f", client.file("hisobot.pdf")?).send_document(api.SendDocument(chat_id: c.chat, document: "attach://f"))?
// Telegram'dagi fayl: raqami bilan, qayta yuklanmaydi. Internetdagi: manzili bilan.
let _ = c.api.send_photo(api.SendPhoto(chat_id: c.chat, photo: "https://example.com/a.jpg"))?
```

Odam yuborgan faylni olish:

```raven
b.on("document", fn(c: bot.Ctx[int]) -> Result[void] {
    let doc = c.message()?.document.or_err("fayl yo'q")?
    let f = c.api.get_file(api.GetFile(file_id: doc.file_id))?
    let data = c.api.client.download(f.file_path.or_err("Telegram faylni bermadi")?)?
    return c.reply("{data.len} bayt")
})
```

Telegram 20 MB dan katta faylni botga bermaydi.

## Limitlar va uzilishlar

- Telegram 429 qaytarsa, Order aytilgan soniyani kutib qayta yuboradi (ko'pi bilan 3 marta).
- Aloqa javobsiz uzilsa, so'rov **qaytarilmaydi** va handler xato oladi: xabar yetgan bo'lishi mumkin, takrorlash uni ikkilantiradi.
- Token xato matnlariga tushmaydi.
