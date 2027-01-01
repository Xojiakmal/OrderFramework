import asyncio, logging, os, sys

import uvloop
from telegram import Update
from telegram.ext import Application, CommandHandler, ConversationHandler, ContextTypes, MessageHandler, filters

load = sys.argv[1]


async def echo(u: Update, c):
    await u.message.reply_text(u.message.text)


def cmd(i):
    async def f(u: Update, c):
        await u.message.reply_text(f"javob{i} {c.args[0]}")

    return f


async def start(u: Update, c):
    await u.message.reply_text("Ismingiz? " + c.args[0])
    return 0


async def name(u: Update, c):
    p = u.message.text.split(" ")
    c.user_data["name"] = p[0]
    await u.message.reply_text("Yoshingiz? " + p[1])
    return 1


async def age(u: Update, c):
    p = u.message.text.split(" ")
    await u.message.reply_text(f"{c.user_data.pop('name')}, {p[0]} yosh {p[1]}")
    return ConversationHandler.END


# Hujjat: suhbat bo'lsa, parallel ishlash yoqilmaydi. PARALLEL=1 tartibni buzadigan tezroq rejimni sinaydi.
b = Application.builder().token("1:T").base_url(os.environ["BOT_SERVER"] + "/bot")
if os.environ.get("PARALLEL"):
    b = b.concurrent_updates(True)
app = b.build()
if load == "echo":
    app.add_handler(MessageHandler(filters.TEXT, echo))
elif load == "route":
    for i in range(100):
        app.add_handler(CommandHandler(f"buyruq{i}", cmd(i)))
else:
    text = filters.TEXT & ~filters.COMMAND
    app.add_handler(ConversationHandler([CommandHandler("start", start)], {0: [MessageHandler(text, name)], 1: [MessageHandler(text, age)]}, []))
asyncio.set_event_loop(uvloop.new_event_loop())
app.run_polling()
