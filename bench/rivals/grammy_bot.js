import { Bot, session } from "grammy";
import { run, sequentialize } from "@grammyjs/runner";

const load = process.argv[2];
const bot = new Bot("1:T", { client: { apiRoot: process.env.BOT_SERVER } });
const key = (ctx) => ctx.chat?.id.toString();
// Hujjat tavsiyasi: runner va chat bo'yicha tartib.
if (!process.env.PLAIN) bot.use(sequentialize(key));

if (load === "echo") {
  bot.on("message:text", (ctx) => ctx.reply(ctx.message.text));
} else if (load === "route") {
  for (let i = 0; i < 100; i++) bot.command("buyruq" + i, (ctx) => ctx.reply(`javob${i} ${ctx.match}`));
} else {
  bot.use(session({ getSessionKey: key, initial: () => ({ step: "" }) }));
  bot.command("start", (ctx) => {
    ctx.session.step = "name";
    return ctx.reply("Ismingiz? " + ctx.match);
  });
  bot.on("message:text", (ctx) => {
    const p = ctx.message.text.split(" ");
    if (ctx.session.step === "name") {
      ctx.session = { step: "age", name: p[0] };
      return ctx.reply("Yoshingiz? " + p[1]);
    }
    const { name } = ctx.session;
    ctx.session = { step: "" };
    return ctx.reply(`${name}, ${p[0]} yosh ${p[1]}`);
  });
}
if (process.env.PLAIN) bot.start();
else run(bot);
