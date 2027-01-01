"""Order va raqiblar: python3 bench/run.py [--only order,aiogram] [--load echo,route,fsm] [--times 3] [--save fayl]

Soxta Telegram serveri 8-15 protsessor oqimlarida, bot 0-oqimda (`1 yadro`) yoki 0-7 da (`8 oqim`) ishlaydi.
Sinovlar navbat bilan: bir vaqtda ishlasa, bir-birining natijasini buzadi. Har biri uchun o'rtancha (median) natija olinadi.
"""
import argparse, json, os, socket, statistics, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = f"{HERE}/rivals/.venv/bin/python"
JS = f"{HERE}/rivals"
# Buyruq va xabarlar soni: har sinov bir necha soniya ketadi.
BOTS = {
    "order": (["{d}/order"], 100000),
    "aiogram": ([PY, f"{JS}/aiogram_bot.py"], 5000),
    "ptb": ([PY, f"{JS}/ptb_bot.py"], 2500),
    "grammy": (["node", f"{JS}/grammy_bot.js"], 10000),
    # Runner'siz: xabarlar bittalab ishlanadi, tarmoq kutilmaydigan sinovda ba'zan tezroq.
    "grammy-1": (["env", "PLAIN=1", "node", f"{JS}/grammy_bot.js"], 10000),
    "telegraf": (["node", f"{JS}/telegraf_bot.js"], 10000),
}


def one(d, bot, load, cpus, env={}):
    cmd, n = BOTS[bot]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    mock = subprocess.Popen(["taskset", "-c", "8-15", f"{d}/mock", "-addr", f"127.0.0.1:{port}", "-load", load, "-n", str(n)], stdout=subprocess.PIPE)
    while socket.socket().connect_ex(("127.0.0.1", port)):
        time.sleep(0.01)
    env = {**os.environ, "BOT_TOKEN": "1:T", "BOT_SERVER": f"http://127.0.0.1:{port}", "NODE_ENV": "production", **env}
    begin = time.time()
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(["taskset", "-c", cpus, *[c.format(d=d) for c in cmd], load], env=env, stdout=err, stderr=err)
        # Bot o'lsa, server abadiy kutib qolmaydi.
        threading.Thread(target=lambda: (p.wait(), mock.terminate()), daemon=True).start()
        line = mock.stdout.readline()
        mock.wait()
        if not line:
            err.seek(0)
            sys.exit(f"{bot} {load}: bot to'xtab qoldi\n{err.read().decode()[-2000:]}")
        r = json.loads(line)
        peak = 0
        if p.poll() is None:
            with open(f"/proc/{p.pid}/status") as f:
                peak = next(int(x.split()[1]) for x in f if x.startswith("VmHWM")) / 1024
        p.kill()
        p.wait()
        if r["replies"] != r["sent"]:
            err.seek(0)
            print(f"{bot} {load}: {r['replies']}/{r['sent']} javob\n{err.read().decode()[-800:]}", file=sys.stderr)
    return {"speed": r["per_second"], "memory": peak, "start": (r["first"] - begin) * 1000, "wrong": r["wrong"], "lost": r["sent"] - r["replies"]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--only", default=",".join(BOTS))
    a.add_argument("--load", default="echo,route,fsm")
    a.add_argument("--cpus", default="0,0-7")
    a.add_argument("--times", type=int, default=3)
    a.add_argument("--save")
    a = a.parse_args()
    out = []
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["go", "build", "-o", f"{d}/mock", "."], cwd=f"{HERE}/mock", check=True)
        if "order" in a.only:
            subprocess.run([os.environ.get("RAVEN", "raven"), "build", "bench/order/main.rv", "-o", f"{d}/order"], cwd=os.path.dirname(HERE), check=True)
        print(f"{'sinov':<7}{'yadro':<7}{'bot':<10}{'xabar/s':>9}{'xotira MB':>11}{'ochilish ms':>13}{'tartibsiz':>11}{'yoqolgan':>10}")
        for load in a.load.split(","):
            for cpus in a.cpus.split(","):
                for bot in a.only.split(","):
                    rs = [one(d, bot, load, cpus) for _ in range(a.times)]
                    m = {k: statistics.median(r[k] for r in rs) for k in rs[0]}
                    out.append({"load": load, "cpus": cpus, "bot": bot, **m})
                    print(f"{load:<7}{cpus:<7}{bot:<10}{m['speed']:>9.0f}{m['memory']:>11.0f}{m['start']:>13.0f}{m['wrong']:>11.0f}{m['lost']:>10.0f}", flush=True)
    if a.save:
        with open(a.save, "w") as f:
            json.dump(out, f, indent=1)


main()
