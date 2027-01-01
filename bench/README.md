# Tezlik

2027-01-01 da o'lchangan: 8 yadroli (16 oqim) kompyuter, Linux 7.4, soxta Telegram serveri (`mock/`), har sinov 3 marta, jadvalda mediana. Bot va server alohida yadrolarda ishlaydi, sinovlar ketma-ket yuradi.

| | Versiya | Sozlama |
|---|---|---|
| Order | Bot API 10.5 | odatdagi: 64 ishchi |
| aiogram | 3.34.0 | uvloop, `SimpleEventIsolation` |
| python-telegram-bot | 22.8 | odatdagi: ketma-ket (parallel rejimi sekinroq chiqdi) |
| grammY | 1.48.1 | runner va `sequentialize`. "1" ustuni: `bot.start()`, xabarlar bittalab |
| Telegraf | 4.16.3 | odatdagi |

## 1 yadro, xabar/s

| Sinov | Order | aiogram | PTB | grammY | grammY 1 | Telegraf | Eng tez raqibdan |
|---|---|---|---|---|---|---|---|
| Echo | **33 373** | 1 825 | 970 | 5 441 | 4 364 | 7 517 | 4.4x |
| 100 buyruq | **33 120** | 1 119 | 933 | 1 930 | 3 672 | 2 239 | 9.0x |
| Suhbat (FSM) | **31 145** | 1 508 | 966 | 4 972 | 4 188 | 6 291 | 5.0x |

## 4 yadro (8 oqim), xabar/s

| Sinov | Order | aiogram | PTB | grammY | grammY 1 | Telegraf |
|---|---|---|---|---|---|---|
| Echo | **96 896** | 1 942 | 993 | 7 377 | 5 116 | 9 681 |
| 100 buyruq | **97 298** | 1 164 | 956 | 2 759 | 4 111 | 2 807 |
| Suhbat (FSM) | **96 808** | 1 692 | 978 | 6 284 | 4 054 | 7 741 |

Raqiblar bitta jarayonda asosan bitta yadrodan foydalanadi. Order uch sinovda deyarli bir xil natija berdi, demak bu yerda chegara soxta server bo'lishi mumkin.

## Xotira va ochilish (1 yadro)

| | Order | aiogram | PTB | grammY | grammY 1 | Telegraf |
|---|---|---|---|---|---|---|
| Xotira, MB | **32–34** | 196–197 | 59–60 | 209–302 | 152–165 | 156–211 |
| Birinchi so'rovgacha, ms | **6–7** | 1 988–2 047 | 196–209 | 75–80 | 77–82 | 77–78 |

Hech bir botda xabar yo'qolmadi va bitta chat ichida tartib buzilmadi.

## Nimani bildirmaydi

- **Haqiqiy Telegram'da farq ancha kichik.** U yerda vaqtni tarmoq va Telegram limitlari belgilaydi (ommaviy xabarda soniyasiga taxminan 30 ta). Bu sonlar bitta serverga qancha bot sig'ishini va protsessor qancha bo'sh qolishini ko'rsatadi.
- 64 ishchi va 50 ms javob vaqtida Order ham soniyasiga ko'pi bilan 1 280 javob yuboradi. Ko'proq kerak bo'lsa `b.workers` ni oshiring.
- Soxta server shifrlanmagan HTTP'da. HTTPS'da raqiblar bilan solishtirilmagan.
- Order so'rovni Raven'ning `http.direct` mijozi bilan yuboradi. Usiz (`http.request`) 1 yadroda 17–21 ming xabar/s chiqqan edi.

## Takrorlash

Go, Node, uv va Raven kerak:

```sh
python3 bench/run.py --cpus 0          # 1 yadro, taxminan 3 daqiqa
python3 bench/run.py --cpus 0-7
python3 bench/run.py --only order,telegraf --load echo
```
