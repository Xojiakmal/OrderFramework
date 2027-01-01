import asyncio, os, sys

import uvloop
from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage, SimpleEventIsolation
from aiogram.types import Message

load = sys.argv[1]
# Bitta chat xabarlari tartibi shu sozlama bilan saqlanadi.
dp = Dispatcher(storage=MemoryStorage(), events_isolation=SimpleEventIsolation())


class Form(StatesGroup):
    name = State()
    age = State()


if load == "echo":

    @dp.message()
    async def echo(m: Message):
        await m.answer(m.text)

elif load == "route":
    for i in range(100):

        async def cmd(m: Message, command: CommandObject, i=i):
            await m.answer(f"javob{i} {command.args}")

        dp.message.register(cmd, Command(f"buyruq{i}"))
else:

    @dp.message(Command("start"))
    async def start(m: Message, state: FSMContext):
        await state.set_state(Form.name)
        await m.answer("Ismingiz? " + m.text.split(" ")[1])

    @dp.message(Form.name)
    async def name(m: Message, state: FSMContext):
        await state.update_data(name=m.text.split(" ")[0])
        await state.set_state(Form.age)
        await m.answer("Yoshingiz? " + m.text.split(" ")[1])

    @dp.message(Form.age)
    async def age(m: Message, state: FSMContext):
        d = await state.get_data()
        await state.clear()
        p = m.text.split(" ")
        await m.answer(f"{d['name']}, {p[0]} yosh {p[1]}")


async def main():
    bot = Bot("1:T", session=AiohttpSession(api=TelegramAPIServer.from_base(os.environ["BOT_SERVER"])))
    await dp.start_polling(bot)


uvloop.run(main())
