import { Telegraf, session } from "telegraf";
import { message } from "telegraf/filters";

const load = process.argv[2];
const bot = new Telegraf("1:T", { telegram: { apiRoot: process.env.BOT_SERVER } });

if (load === "echo") {
  bot.on(message("text"), (ctx) => ctx.reply(ctx.message.text));
} else if (load === "route") {
  for (let i = 0; i < 100; i++) bot.command("buyruq" + i, (ctx) => ctx.reply(`javob${i} ${ctx.payload}`));
} else {
  bot.use(session({ defaultSession: () => ({ step: "" }) }));
  bot.command("start", (ctx) => {
    ctx.session.step = "name";
    return ctx.reply("Ismingiz? " + ctx.payload);
  });
  bot.on(message("text"), (ctx) => {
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
bot.launch();
