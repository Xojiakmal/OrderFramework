"""Botni soxta Telegram serverida sinaydi: python3 tests/live/run.py [nom...]. Har sinov o'z serverida, hammasi parallel."""
import json, os, random, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAVEN = os.environ.get("RAVEN", "raven")
TOKEN = "123:SIRLI_TOKEN"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def until(what, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return
        time.sleep(0.02)
    raise AssertionError("kutilgan holat bo'lmadi")


class Live:
    """Bitta server va bitta bot."""

    def __init__(self, d, fails=(), app="bot", hook=None, **env):
        self.port = free_port()
        self.site = f"http://127.0.0.1:{free_port()}"
        if hook is None:
            hook = app != "bot"
        at = self.site.split("//")[1]
        env = {"PORT": at.split(":")[1], "LISTEN": at, **({"HOOK": f"{self.site}/tg"} if hook else {}), **env}
        self.dir = tempfile.TemporaryDirectory()
        self.mock = subprocess.Popen([f"{d}/mock", "-addr", f"127.0.0.1:{self.port}"])
        until(lambda: socket.socket().connect_ex(("127.0.0.1", self.port)) == 0)
        for f in fails:
            self.fail(**f)
        self.err = tempfile.TemporaryFile()
        self.cmd = [f"{d}/{app}"]
        self.env = {**os.environ, "BOT_TOKEN": TOKEN, "BOT_SERVER": f"http://127.0.0.1:{self.port}", "ASAN_OPTIONS": "detect_leaks=0", **env}
        self.start()

    def start(self):
        self.bot = subprocess.Popen(self.cmd, env=self.env, stderr=self.err, stdout=subprocess.DEVNULL, cwd=self.dir.name)

    def http(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/ctl/{path}", data, timeout=10) as r:
            return r.read()

    def fail(self, method, code=0, text="", times=1, retry_after=0, cut=False):
        self.http("fail", dict(method=method, code=code, text=text, times=times, retry_after=retry_after, cut=cut))

    def say(self, chat, text):
        who = {"id": chat, "is_bot": False, "first_name": "Ali"}
        return int(self.http("push", {"message": {"message_id": 1, "date": 1, "chat": {"id": chat, "type": "private"}, "from": who, "text": text}}))

    def post(self, body, secret=None):
        """Webhook manziliga Telegram o'rniga yozadi, javob kodini qaytaradi."""
        h = {"Content-Type": "application/json"}
        if secret is not None:
            h["X-Telegram-Bot-Api-Secret-Token"] = secret
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{self.site}/tg", body.encode(), h), timeout=10) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def log(self, method="sendMessage"):
        return [c for c in json.loads(self.http("log")) or [] if c["method"] == method]

    def texts(self, chat=None):
        return [c["body"]["text"] for c in self.log() if chat in (None, c["body"]["chat_id"])]

    def stop(self, seconds=5):
        self.bot.send_signal(signal.SIGTERM)
        return self.bot.wait(seconds)

    def stderr(self):
        self.err.seek(0)
        return self.err.read().decode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for p in (self.bot, self.mock):
            p.kill()
            p.wait()
        text = self.stderr()
        assert "SIRLI" not in text, f"token chiqib ketdi: {text}"
        assert "Sanitizer" not in text, text


def test_order(d):
    """Chat ichida tartib saqlanadi, sekin chat boshqalarni kutdirmaydi, hech narsa yo'qolmaydi."""
    with Live(d) as t:
        t.say(1, "kut 1.0")
        t.say(1, "keyingi")
        t.say(2, "tez")
        until(lambda: len(t.texts()) == 3)
        assert t.texts() == ["tez", "kut 1.0", "keyingi"], t.texts()
        rnd = random.Random(1)
        want = {c: [f"kut {rnd.choice([0, 0, 0.005, 0.02])} {i}" for i in range(20)] for c in range(10, 60)}
        for i in range(20):
            for c in want:
                t.say(c, want[c][i])
        until(lambda: len(t.texts()) == 1003)
        for c in want:
            assert t.texts(c) == want[c], (c, t.texts(c))
        assert t.log("deleteWebhook")[0]["body"] == {"drop_pending_updates": False}
        assert t.log("setMyCommands")[0]["body"] == {"commands": [{"command": "start", "description": "Boshlash"}]}


def test_429(d):
    """429 da `retry_after` kutiladi, xabar bir marta yetadi va tartib saqlanadi."""
    with Live(d) as t:
        t.fail("sendMessage", 429, "Too Many Requests: retry after 1", times=2, retry_after=1)
        for i in range(3):
            t.say(1, f"a{i}")
        until(lambda: len(t.texts()) == 5)
        assert t.texts() == ["a0", "a0", "a0", "a1", "a2"], t.texts()
        at = [c["at"] for c in t.log()]
        assert at[1] - at[0] >= 1 and at[2] - at[1] >= 1, at


def test_cut(d):
    """Uzilgan `sendMessage` qaytarilmaydi; `getUpdates` xatolaridan keyin bot o'zi tiklanadi."""
    with Live(d) as t:
        t.fail("sendMessage", cut=True)
        t.say(1, "yo'qoladi")
        t.say(1, "yetadi")
        until(lambda: len(t.texts()) == 2)
        t.fail("getUpdates", cut=True)
        t.fail("getUpdates", 502, "Bad Gateway")
        t.fail("getUpdates", 409, "Conflict: terminated by other getUpdates request")
        for i in range(3):
            t.say(1, f"b{i}")
        until(lambda: len(t.texts()) >= 5)
        time.sleep(0.3)
        assert t.texts() == ["yo'qoladi", "yetadi", "b0", "b1", "b2"], t.texts()
        assert t.bot.poll() is None
        t.say(1, "oxiri")
        until(lambda: t.texts()[-1] == "oxiri")
        assert "boshqa bot ham ishlayapti" in t.stderr(), t.stderr()


def test_panic(d):
    """Panic faqat o'z xabarini to'xtatadi, ishchi oqim ham saqlanadi."""
    with Live(d, WORKERS="2") as t:
        for i in range(10):
            t.say(1, "panic")
            t.say(1, f"p{i}")
        until(lambda: len(t.texts()) == 10)
        assert t.texts() == [f"p{i}" for i in range(10)]


def test_stop(d):
    """SIGTERM: olingan xabarlar tugatiladi va tasdiqlanadi, chiqish kodi 0."""
    with Live(d) as t:
        for i in range(3):
            last = t.say(1, f"kut 0.3 {i}")
        until(lambda: len(t.texts()) == 1)
        begin = time.time()
        assert t.stop() == 0
        assert time.time() - begin < 2
        assert t.texts() == [f"kut 0.3 {i}" for i in range(3)], t.texts()
        assert int(t.http("offset")) == last + 1


def test_idle_stop(d):
    """Bo'sh turgan bot long polling tugashini kutmaydi."""
    with Live(d) as t:
        until(lambda: "ishlayapti" in t.stderr())
        begin = time.time()
        assert t.stop() == 0
        assert time.time() - begin < 1


def test_queue(d):
    """Navbat to'lsa Telegram'dan yangisi olinmaydi."""
    with Live(d, WORKERS="2", QUEUE="100") as t:
        ids = [t.say(c, "kut 0.01") for c in range(1, 601)]
        most, end = 0, time.time() + 20
        while len(t.texts()) < 600:
            assert time.time() < end, len(t.texts())
            most = max(most, int(t.http("offset")) - ids[0] - len(t.texts()))
            time.sleep(0.02)
        assert most <= 210, most
        assert sorted(c["body"]["chat_id"] for c in t.log()) == list(range(1, 601))


def test_token(d):
    """Noto'g'ri token tushunarli xato beradi, ish paytida bekor qilingani ham."""
    with Live(d, [dict(method="getMe", code=401, text="Unauthorized")]) as t:
        assert t.bot.wait(5) == 1
        assert "token noto'g'ri" in t.stderr(), t.stderr()
    with Live(d) as t:
        t.fail("getUpdates", 401, "Unauthorized")
        t.say(1, "a")
        assert t.bot.wait(5) == 1
        assert "token bekor qilingan" in t.stderr(), t.stderr()


def test_steps(d):
    """Suhbat `kill -9` dan keyin ham to'xtagan joyidan davom etadi."""
    with Live(d, DB=f"sqlite:{d}/steps.db") as t:
        for c in range(1, 21):
            t.say(c, "/reg")
            t.say(c, f"Ism{c}")
        until(lambda: len(t.texts()) == 40)
        t.bot.kill()
        t.bot.wait()
        t.start()
        for c in range(1, 21):
            t.say(c, str(c))
            t.say(c, "tamom")
        until(lambda: len(t.texts()) >= 80)
        for c in range(1, 21):
            assert t.texts(c) == ["Ism?", "Yosh?", f"Ism{c} {c}", "tamom"], t.texts(c)


def test_jobs(d):
    """Kechiktirilgan ish `kill -9` dan keyin ham bajariladi, chala qolgani yana boshlanadi, tugagani takrorlanmaydi."""
    with Live(d, DB=f"sqlite:{d}/jobs.db") as t:
        t.say(1, "/keyin 0 tez")
        until(lambda: "eslatma tez" in t.texts(1))
        t.say(2, "/keyin 2 kech")
        t.say(3, "/keyin 0 sekin")
        until(lambda: len(t.texts()) == 4)
        time.sleep(0.8)
        t.bot.kill()
        t.bot.wait()
        assert "eslatma sekin" not in t.texts(3)
        time.sleep(1.5)
        t.start()
        until(lambda: len(t.texts()) == 6)
        time.sleep(1)
        assert t.texts(1) == ["yozildi", "eslatma tez"] and t.texts(2) == ["yozildi", "eslatma kech"] and t.texts(3) == ["yozildi", "eslatma sekin"], t.texts()
        # Ish ustida to'xtatilsa, tugatiladi.
        t.say(4, "/keyin 0 sekin")
        until(lambda: len(t.texts()) == 7)
        time.sleep(0.8)
        assert t.stop() == 0
        assert t.texts(4) == ["yozildi", "eslatma sekin"], t.texts(4)


def test_timer(d):
    """Jadval o'z vaqtida yuradi va ikki marta ishlamaydi."""
    with Live(d, TICK="1") as t:
        until(lambda: len(t.texts(9)) == 4)
        at = [c["at"] for c in t.log()]
        assert all(0.4 < b - a < 2.1 for a, b in zip(at, at[1:])) and at[3] - at[0] > 2, at


def test_cast(d):
    """Ommaviy xabar `kill -9` dan keyin davom etadi, hech kimga ikki marta bormaydi, bloklaganlar va uzilganlar ajratiladi."""
    n = 400
    with Live(d, DB=f"sqlite:{d}/cast.db", RATE="200") as t:
        t.say(1, f"/hammaga {n}")
        until(lambda: len(t.texts(1)) == 1)
        cast = t.texts(1)[0].split()[1]
        until(lambda: t.texts().count("yangilik") > 50)
        t.fail("sendMessage", 403, "Forbidden: bot was blocked by the user", times=3)
        t.fail("sendMessage", 400, "Bad Request: chat not found", times=2)
        t.fail("sendMessage", 429, "Too Many Requests: retry after 1", times=1, retry_after=1)

        def sent():
            each = {}
            for c in t.log():
                if c["body"]["text"] == "yangilik":
                    each[c["body"]["chat_id"]] = each.get(c["body"]["chat_id"], 0) + 1
            return each
        # 429 olgani qayta yuborilgach o'ldiriladi.
        until(lambda: len(sent()) > 120 and max(sent().values()) == 2)
        t.bot.kill()
        t.bot.wait()
        t.start()
        until(lambda: t.texts().count("yangilik") > 200)
        t.fail("sendMessage", cut=True)
        last = [-1, 0]

        def quiet():
            k = len(t.texts())
            if k != last[0]:
                last[:] = [k, time.time()]
            return time.time() - last[1] > 2.5
        until(quiet, 30)
        t.say(1, f"/holat {cast}")
        until(lambda: len(t.texts(1)) == 2)
        got = t.texts(1)[1]
        import re
        v = {k: int(x) for k, x in re.findall(r"(\w+): (\d+)", got)}
        assert v["total"] == n and v["waiting"] == 0 and v["blocked"] == 3 and v["failed"] == 2 and "finished: true" in got, got
        assert v["sent"] + v["unknown"] == n - 5 and 1 <= v["unknown"] <= 33, got
        each = sent()
        # Faqat 429 olgani qayta so'raladi, javobsiz uzilgani emas. O'lim paytida belgilangani yuborilmay qolishi mumkin: u "noma'lum" hisobida.
        assert sum(x - 1 for x in each.values()) == 1, each
        assert n - len(each) <= v["unknown"], (n - len(each), got)


def test_offline(d):
    """Tarmoq yo'q paytda ommaviy xabar yo'qolmaydi: aloqa tiklangach davom etadi."""
    with Live(d, DB=f"sqlite:{d}/off.db", RATE="50") as t:
        t.say(1, "/hammaga 100")
        until(lambda: t.texts().count("yangilik") > 20)
        t.mock.kill()
        t.mock.wait()
        time.sleep(1.5)
        t.mock = subprocess.Popen([f"{d}/mock", "-addr", f"127.0.0.1:{t.port}"])
        until(lambda: socket.socket().connect_ex(("127.0.0.1", t.port)) == 0)

        def state():
            t.say(1, "/holat 1")
            time.sleep(0.5)
            return any("finished: true" in x for x in t.texts(1))
        until(state, 30)
        got = [x for x in t.texts(1) if "finished: true" in x][0]
        assert "failed: 0" in got and "waiting: 0" in got, got


def hooked(d, app):
    """Webhook: tartib, maxfiy token, takror, buzilgan so'rov va SIGTERM."""
    with Live(d, app=app, hook=True, TICK="1", DB=f"sqlite:{d}/{app}.db") as t:
        t.say(1, "kut 0.5")
        t.say(1, "keyingi")
        t.say(2, "tez")
        until(lambda: len(t.texts(1)) + len(t.texts(2)) == 3)
        assert [x for x in t.texts() if x != "tik"] == ["tez", "kut 0.5", "keyingi"], t.texts()
        want = {c: [f"kut {0.002 * (i % 3)} {i}" for i in range(20)] for c in range(10, 40)}
        for i in range(20):
            for c in want:
                t.say(c, want[c][i])
        until(lambda: sum(len(t.texts(c)) for c in want) == 600)
        for c in want:
            assert t.texts(c) == want[c], (c, t.texts(c))
        setup = t.log("setWebhook")[0]["body"]
        assert setup["url"] == f"{t.site}/tg" and "message" in setup["allowed_updates"], setup
        key = setup["secret_token"]
        assert len(key) >= 32 and key.isalnum(), key
        who = {"id": 50, "is_bot": False, "first_name": "Ali"}
        one = json.dumps({"update_id": 777, "message": {"message_id": 1, "date": 1, "chat": {"id": 50, "type": "private"}, "from": who, "text": "bir"}})
        assert [t.post(one), t.post(one, "x" + key[1:]), t.post(one, "")] == [401] * 3
        assert [t.post(one, key), t.post(one, key)] == [200, 200]
        assert [t.post(x, key) for x in ("", "salom", "{", "[]", "{}", '{"update_id":5}', one[:60])] == [400] * 7
        if app != "bot":
            assert urllib.request.urlopen(t.site, timeout=5).read() == b"sayt"
        until(lambda: "tik" in t.texts(9))
        assert t.texts(50) == ["bir"], t.texts(50)
        for i in range(3):
            t.say(60, f"kut 0.3 {i}")
        until(lambda: t.texts(60))
        begin = time.time()
        assert t.stop() == 0, t.stderr()
        assert time.time() - begin < 3
        assert t.texts(60) == [f"kut 0.3 {i}" for i in range(3)], t.texts(60)
        assert not t.log("deleteWebhook")


def test_hook(d):
    hooked(d, "bot")


def test_web(d):
    hooked(d, "site")


def test_astra(d):
    hooked(d, "astra")


def test_web_polling(d):
    """Manzil berilmasa, ilova ichidagi bot polling bilan ishlaydi; sayt yopilgach bot ham to'xtaydi."""
    with Live(d, app="site", hook=False) as t:
        t.say(1, "a")
        t.say(1, "kut 0.5")
        until(lambda: len(t.texts()) == 1)
        assert t.stop() == 0
        assert t.texts() == ["a", "kut 0.5"], t.texts()
        assert t.log("deleteWebhook")


def test_hook_full(d):
    """Navbat to'lsa 503 qaytadi, Telegram qayta yuboradi va hech narsa yo'qolmaydi."""
    with Live(d, hook=True, WORKERS="1", QUEUE="100") as t:
        until(lambda: t.log("setWebhook"))
        key = t.log("setWebhook")[0]["body"]["secret_token"]

        def one(i):
            m = {"message_id": 1, "date": 1, "chat": {"id": i, "type": "private"}, "from": {"id": i, "is_bot": False, "first_name": "A"}, "text": "kut 0.02"}
            return t.post(json.dumps({"update_id": 5000 + i, "message": m}), key)
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(one, range(1, 301)))
        assert set(got) == {200, 503} and 100 <= got.count(200) < 300, {c: got.count(c) for c in got}
        for i, code in enumerate(got, 1):
            while code != 200:
                time.sleep(0.02)
                code = one(i)
        until(lambda: len(t.texts()) == 300, 20)
        assert sorted(c["body"]["chat_id"] for c in t.log()) == list(range(1, 301))


def test_hook_restart(d):
    """SIGTERM va qayta yonish paytida kelgan xabarlar yo'qolmaydi va takrorlanmaydi."""
    with Live(d, hook=True) as t:
        until(lambda: t.log("setWebhook"))
        n = 0
        for turn in range(3):
            for _ in range(40):
                t.say(n % 7 + 1, f"kut 0.01 {n}")
                n += 1
            assert t.stop() == 0, t.stderr()
            for _ in range(20):
                t.say(n % 7 + 1, f"kut 0.01 {n}")
                n += 1
            t.start()
        until(lambda: len(t.texts()) >= n)
        time.sleep(0.3)
        for c in range(1, 8):
            assert t.texts(c) == [f"kut 0.01 {i}" for i in range(n) if i % 7 + 1 == c], t.texts(c)


def test_hook_refused(d):
    """Telegram manzilni qabul qilmasa, sababi bilan to'xtaydi."""
    with Live(d, [dict(method="setWebhook", code=400, text="Bad Request: bad webhook: HTTPS url must be provided")], hook=True) as t:
        assert t.bot.wait(5) == 1
        assert "bad webhook" in t.stderr(), t.stderr()


def test_file(d):
    with Live(d) as t:
        t.say(5, "fayl")
        until(lambda: t.log("sendDocument"))
        c = t.log("sendDocument")[0]
        assert c["body"] == {"chat_id": "5", "document": "attach://f", "caption": "yozuv 5"}, c
        assert c["files"] == {"f": "a %22b%22.txt:salom\r\n--x"}, c


def main():
    tests = {k[5:]: f for k, f in globals().items() if k.startswith("test_")}
    names = sys.argv[1:] or list(tests)
    with tempfile.TemporaryDirectory() as d:
        san = ["--sanitize"] if os.environ.get("SANITIZE") else []
        builds = [
            subprocess.Popen(["go", "build", "-o", f"{d}/mock", "."], cwd=f"{ROOT}/bench/mock"),
        ]
        builds += [subprocess.Popen([RAVEN, "build", *san, f"tests/live/{x}.rv", "-o", f"{d}/{x}"], cwd=ROOT) for x in ("bot", "site")]
        # Astra shu repo'da yo'q: yonidagi papkadan vaqtinchalik loyihaga ulanadi.
        astra = os.environ.get("ASTRA", f"{os.path.dirname(ROOT)}/AstraFramework")
        if os.path.isdir(f"{astra}/astra"):
            os.makedirs(f"{d}/project/vendor")
            os.symlink(f"{astra}/astra", f"{d}/project/vendor/astra")
            os.symlink(f"{ROOT}/order", f"{d}/project/vendor/order")
            for x in ("astra", "parts"):
                shutil.copy(f"{ROOT}/tests/live/{x}.rv", f"{d}/project/")
            builds.append(subprocess.Popen([RAVEN, "build", *san, "astra.rv", "-o", f"{d}/astra"], cwd=f"{d}/project"))
        elif "astra" in names:
            names.remove("astra")
            print("? live astra: o'tkazib yuborildi, AstraFramework topilmadi (ASTRA=/yo'l)")
        if any([b.wait() for b in builds]):
            return 1

        def one(name):
            try:
                tests[name](d)
                return f"+ live {name}", True
            except Exception as e:
                return f"- live {name}: {type(e).__name__} {e}", False

        bad = 0
        with ThreadPoolExecutor(8) as pool:
            for text, good in pool.map(one, names):
                print(text, flush=True)
                bad += not good
        return bad > 0


sys.exit(main())
