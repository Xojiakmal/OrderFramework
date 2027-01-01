#!/usr/bin/env python3
"""Telegram Bot API spetsifikatsiyasidan `order/api.rv` ni yaratadi.

python3 tools/gen.py           yozadi
python3 tools/gen.py --check   fayl spetsifikatsiyaga mosligini tekshiradi
python3 tools/gen.py --fetch   yangi spetsifikatsiyani yuklab oladi, keyin yozadi

Spetsifikatsiya: https://github.com/PaulSonOfLars/telegram-bot-api-spec (MIT).
"""
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = ROOT / "tools/api.json"
OUT = ROOT / "order/api.rv"
URL = "https://raw.githubusercontent.com/PaulSonOfLars/telegram-bot-api-spec/main/api.json"

KEYWORDS = set(
    "fn struct enum let var if else while for in match return break continue and or not "
    "true false inout self import extern spawn".split()
)
PLAIN = {"Integer": "int", "Float": "float", "Boolean": "bool", "String": "str"}
# Shu fayldagi yozilgan nomlar: Telegram tipi bilan to'qnashmasin.
OURS = {"Api"}

if "--fetch" in sys.argv:
    SPEC.write_bytes(urllib.request.urlopen(URL, timeout=60).read())
spec = json.loads(SPEC.read_text())
types, methods = spec["types"], spec["methods"]


def base(t):
    return t.replace("Array of ", "")


def reach(roots):
    seen, queue = set(), list(roots)
    while queue:
        t = base(queue.pop())
        if t in seen or t not in types:
            continue
        seen.add(t)
        queue += types[t].get("subtypes", [])
        queue += [x for f in types[t].get("fields", []) for x in f["types"]]
    return seen


# Telegram'dan keladigan va unga yuboriladigan tiplar.
incoming = reach(["Update", "ResponseParameters"] + [r for m in methods.values() for r in m["returns"]])
outgoing = reach([x for m in methods.values() for f in m.get("fields", []) for x in f["types"]])


def union(name):
    """Birlashma tip qanday ifodalanadi: bitta struct, boshqa tipning o'zi yoki `json.Json`."""
    subs = types[name]["subtypes"]
    if name not in incoming or any(s not in types for s in subs):
        return "json"
    # Bittasi qolganlarini o'z ichiga olsa, birlashma shuning o'zi (`MaybeInaccessibleMessage` -> `Message`).
    names = {s: {f["name"] for f in types[s].get("fields", [])} for s in subs}
    for s in subs:
        if all(names[x] <= names[s] for x in subs) and len(names[s]) > 20:
            return s
    return "merge"


def merge(name):
    """Birlashmaning hamma maydonlari. Har turda majburiy bo'lmagani ixtiyoriy, tipi har xili `json.Json`."""
    subs = [types[s].get("fields", []) for s in types[name]["subtypes"]]
    out = {}
    for fields in subs:
        for f in fields:
            old = out.setdefault(f["name"], {**f, "n": 0})
            old["n"] += bool(f["required"])
            if old["types"] != f["types"]:
                old["types"] = ["?"]
    for f in out.values():
        f["required"] = f["n"] == len(subs)
    kinds = []
    for s in types[name]["subtypes"]:
        v = [constant(f) for f in types[s].get("fields", []) if constant(f)]
        kinds += v[:1]
    first = next(iter(out.values()))
    first["description"] = "Turi: " + ", ".join(kinds)
    return list(out.values())


def constant(f):
    m = re.search(r"(?:, must be |, always [\"“])([a-z0-9_]+)[\"”]?$", f["description"])
    return m and m[1]


def raven(ts):
    """Telegram tipi Raven'da."""
    if len(ts) > 1:
        return "json.Json"
    t = ts[0]
    if t.startswith("Array of "):
        return f"List[{raven([t[9:]])}]"
    if t in PLAIN:
        return PLAIN[t]
    if t == "InputFile":
        return "str"
    if t not in types:
        if t != "?":
            sys.exit(f"noma'lum tip: {t}")
        return "json.Json"
    if types[t].get("subtypes"):
        kind = union(t)
        return {"json": "json.Json", "merge": t}.get(kind, kind)
    # Maydonsiz tip: faqat borligi muhim.
    return t if types[t].get("fields") else "json.Json"


def line(text, limit=150):
    """Tavsifning birinchi gapi."""
    text = re.sub(r"\s+", " ", text).strip()
    text = re.split(r"(?<=[a-z0-9)”\"])\. ", text)[0].rstrip(".")
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


out = []


def put_struct(name, fields, text):
    out.append(f"// {line(text)}")
    out.append(f"struct {name} {{")
    for f in fields:
        if f["name"] in KEYWORDS:
            sys.exit(f"{name}.{f['name']}: Raven kalit so'zi")
        t, c = raven(f["types"]), constant(f) if f["types"] == ["String"] else None
        d = re.sub(r"^Optional\. ", "", f["description"])
        if c and f["required"]:
            value = f'str = "{c}"'
        elif f["required"]:
            value = t
        elif t == "json.Json":
            value = f"{t} = json.Json.null"
        else:
            value = f"Option[{t}] = none"
        if d.startswith("Turi: "):
            out.append(f"    // {d}")
        out.append(f"    {f['name']}: {value}")
    out.append("}")
    out.append("")


version = re.sub(r"^Bot API ", "", spec["version"])
out.append(f"""// Telegram Bot API {version} ({spec["release_date"]}): hamma tiplar va metodlar.
// Bu faylni `tools/gen.py` yaratadi, qo'lda o'zgartirilmaydi.
//
// - Ixtiyoriy maydon `Option`, qiymati `some(...)` bilan beriladi. `json.Json` maydonga esa qiymatning o'zi.
// - Fayl (`InputFile`) satr: `file_id`, havola yoki `api.attach(...)` bilan biriktirilgan faylning `attach://nomi`.
// - Telegram bir necha ko'rinishda yuboradigan tip bitta struct: `type` yoki `status` turini aytadi,
//   faqat ba'zi turlarda bor maydonlar `Option`.
import json
import order/client

let VERSION = "{version}"

// Telegram'ga so'rovlar. Har metod bitta so'rov: `c.api.send_message(api.SendMessage(chat_id: 1, text: "Salom"))?`.
struct Api {{ client: client.Client }}

// Shu so'rovga fayl biriktiradi, maydonda `attach://nom` deb yoziladi:
// `c.api.attach("rasm", client.file("a.png")?).send_photo(api.SendPhoto(chat_id: 1, photo: "attach://rasm"))`.
fn Api.attach(self, name: str, file: client.File) -> Api {{ return Api(client: self.client.attach(name, file)) }}
""")



def names(fn, text, items):
    out.append(f"// {text}")
    out.append(f"fn {fn}() -> List[str] {{")
    out.append("    return [" + ", ".join(f'"{x}"' for x in items) + "]")
    out.append("}\n")


names("updates", "Yangilanish turlari.", [f["name"] for f in types["Update"]["fields"] if f["name"] != "update_id"])
names("contents", "Xabarda bo'lishi mumkin bo'lgan narsalar.", [f["name"] for f in types["Message"]["fields"] if not f["required"]])

made = set()
for name, t in types.items():
    if name in OURS:
        sys.exit(f"{name} nomi band")
    if t.get("subtypes"):
        if union(name) != "merge":
            continue
        put_struct(name, merge(name), " ".join(t.get("description", [name])))
    elif t.get("fields"):
        # Faqat birlashma ichida keladigan tip alohida kerak emas.
        up = [u for u in types if name in types[u].get("subtypes", [])]
        used = any(
            base(x) == name
            for owner in [*types.values(), *methods.values()]
            for f in owner.get("fields", [])
            for x in f["types"]
        ) or any(base(r) == name for m in methods.values() for r in m["returns"])
        if up and not used and all(union(u) == "merge" for u in up):
            continue
        put_struct(name, t["fields"], " ".join(t.get("description", [name])))
    else:
        continue
    made.add(name)

for name, m in methods.items():
    snake = re.sub(r"(?<!^)([A-Z])", r"_\1", name).lower()
    params = name[0].upper() + name[1:]
    fields = m.get("fields", [])
    text = " ".join(m.get("description", [name]))
    if fields:
        if params in made or params in OURS:
            sys.exit(f"{params} nomi band")
        made.add(params)
        put_struct(params, fields, f"`{snake}` parametrlari.")
    rets = m["returns"]
    args = f"p: {params}" if fields else ""
    body = "json.compact(p)" if fields else '"{}"'.replace("{}", "\\{\\}")
    out.append(f"// {line(text)}")
    sign = f"fn Api.{snake}(self{', ' + args if args else ''})"
    if rets == ["Boolean"]:
        out.append(f'{sign} -> Result[void] {{ return self.client.run("{name}", {body}) }}')
    elif rets == ["Message", "Boolean"]:
        # Inline xabarda Telegram `true` qaytaradi, o'zgargan xabarni emas.
        out.append(f'{sign} -> Result[Option[Message]] {{ return self.client.maybe("{name}", {body}) }}')
    elif len(rets) == 1:
        out.append(f'{sign} -> Result[{raven(rets)}] {{ return self.client.call("{name}", {body}) }}')
    else:
        sys.exit(f"{name}: natija turlari {rets}")
    out.append("")

text = "\n".join(out).rstrip() + "\n"
for t in set(re.findall(r"(?:: |\[)([A-Z][A-Za-z0-9]+)", re.sub(r"//.*", "", text))) - made:
    if t not in ("Option", "List", "Result", "Api"):
        sys.exit(f"{t} yaratilmagan")

old = OUT.read_text() if OUT.exists() else ""
if "--check" in sys.argv:
    if old != text:
        sys.exit("order/api.rv eskirgan: python3 tools/gen.py")
    print(f"order/api.rv mos: Bot API {version}, {len(methods)} metod")
else:
    OUT.write_text(text)
    print(f"Bot API {version}: {len(made)} struct, {len(methods)} metod, {len(text)} bayt")
