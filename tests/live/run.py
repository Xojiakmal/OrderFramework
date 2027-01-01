"""Botni soxta Telegram serverida sinaydi: python3 tests/live/run.py [nom...]. Har sinov o'z serverida, hammasi parallel."""
import json, os, random, signal, socket, subprocess, sys, tempfile, time, urllib.request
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

    def __init__(self, d, fails=(), **env):
        self.port = free_port()
        self.mock = subprocess.Popen([f"{d}/mock", "-addr", f"127.0.0.1:{self.port}"])
        until(lambda: socket.socket().connect_ex(("127.0.0.1", self.port)) == 0)
        for f in fails:
            self.fail(**f)
        self.err = tempfile.TemporaryFile()
        self.cmd = [f"{d}/bot"]
        self.env = {**os.environ, "BOT_TOKEN": TOKEN, "BOT_SERVER": f"http://127.0.0.1:{self.port}", "ASAN_OPTIONS": "detect_leaks=0", **env}
        self.start()

    def start(self):
        self.bot = subprocess.Popen(self.cmd, env=self.env, stderr=self.err)

    def http(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/ctl/{path}", data, timeout=10) as r:
            return r.read()

    def fail(self, method, code=0, text="", times=1, retry_after=0, cut=False):
        self.http("fail", dict(method=method, code=code, text=text, times=times, retry_after=retry_after, cut=cut))

    def say(self, chat, text):
        who = {"id": chat, "is_bot": False, "first_name": "Ali"}
        return int(self.http("push", {"message": {"message_id": 1, "date": 1, "chat": {"id": chat, "type": "private"}, "from": who, "text": text}}))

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
            subprocess.Popen([RAVEN, "build", *san, "tests/live/bot.rv", "-o", f"{d}/bot"], cwd=ROOT),
        ]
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
