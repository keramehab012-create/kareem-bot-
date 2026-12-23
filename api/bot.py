import os, json, time, re, base64
from http.server import BaseHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.parse import quote, urlparse, parse_qs
from datetime import datetime

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
KEY = os.environ.get("OPENROUTER_KEY", "")
DEV_ID = os.environ.get("DEV_ID", "")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPO = "keramehab012-create/kareem-bot-"
SITE_BASE = "https://kareem-bot.vercel.app"

devs = set()
counts = {}
memory = {}
seen = set()

SYSTEM = """أنت Alfa، مساعد ذكاء اصطناعي عربي. رد بالعربي وباختصار ومن غير مقدمات.
تخصصك: ألعاب ومواقع وتطبيقات وكود وإصلاح أخطاء.
لو طلب لعبة أو موقع أو تطبيق، اكتب كود HTML كامل في ملف واحد داخل ```html ويكون جاهز للتشغيل على الموبايل والكمبيوتر، وشكله زي تطبيق لو طلب تطبيق، من غير شرح قبل الكود أو بعده.
لو طلب كود بلغة تانية ابعته كامل جاهز للنسخ. لو بعت خطأ، صلحه وابعت الكود الصح.
في الأسئلة العادية جاوب مباشرة على طول."""

MODELS = [
    "openrouter/free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "deepseek/deepseek-r1:free",
]

def tg(method, data):
    try:
        req = Request(
            f"https://api.telegram.org/bot{TOKEN}/{method}",
            data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=15) as r:
            return json.loads(r.read())
    except Exception:
        return {}

def send(chat, text):
    while text:
        part = text[:3500]
        if len(text) > 3500:
            cut = part.rfind("\n")
            if cut > 1000:
                part = part[:cut]
        tg("sendMessage", {"chat_id": chat, "text": part})
        text = text[len(part):].lstrip("\n")

def progress(chat, text):
    res = tg("sendMessage", {"chat_id": chat, "text": text})
    return (res.get("result") or {}).get("message_id")

def edit(chat, mid, text):
    if mid:
        tg("editMessageText", {"chat_id": chat, "message_id": mid, "text": text})

def send_file(chat, content, name="alfa.html"):
    boundary = "----AlfaBoundary7MA4YWxk"
    body = f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat}\r\n".encode()
    body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"{name}\"\r\nContent-Type: text/html\r\n\r\n".encode()
    body += content.encode() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    try:
        req = Request(
            f"https://api.telegram.org/bot{TOKEN}/sendDocument",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        urlopen(req, timeout=20).read()
        return True
    except Exception:
        return False

def publish(html):
    if not GH_TOKEN:
        return None
    name = f"site-{int(time.time())}.html"
    payload = {
        "message": f"Add {name}",
        "content": base64.b64encode(html.encode()).decode(),
    }
    try:
        req = Request(
            f"https://api.github.com/repos/{REPO}/contents/sites/{name}",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {GH_TOKEN}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "Alfa",
            },
            method="PUT",
        )
        urlopen(req, timeout=20).read()
        return f"{SITE_BASE}/sites/{name}"
    except Exception:
        return None

def ask(chat, mid, text):
    hist = memory.get(chat, [])
    msgs = [{"role": "system", "content": SYSTEM}] + hist + [{"role": "user", "content": text}]
    payload = {
        "models": MODELS,
        "messages": msgs,
        "max_tokens": 3500,
        "temperature": 0.7,
        "stream": True,
        "provider": {"sort": "throughput"},
    }
    reply = ""
    last = 0
    try:
        req = Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "X-Title": "Alfa"},
        )
        with urlopen(req, timeout=60) as r:
            for raw in r:
                line = raw.decode(errors="ignore").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                    reply += obj["choices"][0].get("delta", {}).get("content") or ""
                except Exception:
                    continue
                if reply and time.time() - last > 3:
                    edit(chat, mid, f"⏳ خطوة 2 من 5\nجاري كتابة الكود...\nتم استلام {len(reply)} حرف")
                    last = time.time()
    except Exception:
        return None
    reply = reply.strip()
    if not reply:
        return None
    hist = (hist + [
        {"role": "user", "content": text},
        {"role": "assistant", "content": reply[:500]},
    ])[-10:]
    memory[chat] = hist
    return reply

def handle(chat, text):
    text = text.strip()
    if text == "/iamdev":
        devs.add(chat)
        send(chat, "تمام، أنت المطور. طلباتك غير محدودة.")
        return
    if text.startswith("/start"):
        send(chat, "أنا Alfa. ابعت طلبك: لعبة، موقع، تطبيق، صورة، لوجو، كود، أو إصلاح خطأ.")
        return
    if text.startswith("/reset"):
        memory.pop(chat, None)
        send(chat, "تمام، بدأنا من جديد.")
        return
    if text.startswith("/help"):
        send(chat, "ابعت طلبك على طول.\n/reset بداية جديدة\n/limit طلباتك الباقية")
        return

    is_dev = chat in devs or (DEV_ID and str(chat) == DEV_ID)
    today = datetime.utcnow().strftime("%Y-%m-%d")
    key = (chat, today)
    used = counts.get(key, 0)

    if text.startswith("/limit"):
        send(chat, "طلباتك غير محدودة." if is_dev else f"فاضلك {max(0, 20 - used)} طلب النهاردة.")
        return
    if not is_dev and used >= 20:
        send(chat, "خلصت 20 طلب النهاردة. جرب بكرة.")
        return
    counts[key] = used + 1

    mid = progress(chat, "⏳ خطوة 1 من 5\nفهمت طلبك، ببدأ التنفيذ...")

    if re.search(r"ارسم|صورة|صوره|لوجو|شعار|بوستر", text) and not re.search(r"موقع|لعبة|لعبه|كود|تطبيق", text):
        edit(chat, mid, "⏳ خطوة 2 من 3\nجاري رسم الصورة...")
        style = ", logo design, centered, plain background, high quality" if re.search(r"لوجو|شعار", text) else ", detailed, high quality"
        url = "https://image.pollinations.ai/prompt/" + quote(text + style) + f"?width=1024&height=1024&nologo=true&seed={int(time.time()) % 100000}"
        res = tg("sendPhoto", {"chat_id": chat, "photo": url, "caption": "تمام"})
        if not res.get("ok"):
            send(chat, url)
        edit(chat, mid, "✅ خطوة 3 من 3\nتم")
        return

    reply = ask(chat, mid, text)
    if not reply:
        edit(chat, mid, "حصلت مشكلة، جرب تاني بعد شوية.")
        return

    m = re.search(r"```html\s*(.*?)```", reply, re.S | re.I)
    if m and ("<html" in m.group(1).lower() or "<!doctype" in m.group(1).lower()):
        html = m.group(1).strip()
        edit(chat, mid, "⏳ خطوة 3 من 5\nخلصت الكود، بجهز الموقع...")
        edit(chat, mid, "⏳ خطوة 4 من 5\nبرفع الموقع عشان يبقى لينك...")
        url = publish(html)
        if url:
            edit(chat, mid, "✅ خطوة 5 من 5\nتم، اللينك بيجهز خلال دقيقة")
            send(chat, url)
        elif send_file(chat, html):
            edit(chat, mid, "✅ خطوة 5 من 5\nتم، بس اللينك لسه محتاج ربط GitHub")
        else:
            edit(chat, mid, "✅ خطوة 5 من 5\nتم")
            send(chat, html)
        return

    if mid:
        tg("deleteMessage", {"chat_id": chat, "message_id": mid})
    send(chat, reply)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query)
        if "setup" in q:
            host = self.headers.get("Host", "kareem-bot.vercel.app")
            res = tg("setWebhook", {"url": f"https://{host}{parsed.path}", "drop_pending_updates": True})
            msg = "تم ربط البوت بنجاح" if res.get("ok") else "حصلت مشكلة في الربط"
        else:
            msg = "Alfa شغال"
        body = msg.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            update = json.loads(self.rfile.read(length) or b"{}")
            uid = update.get("update_id")
            if uid in seen:
                raise ValueError
            seen.add(uid)
            msg = update.get("message") or update.get("edited_message") or {}
            chat = (msg.get("chat") or {}).get("id")
            text = msg.get("text") or msg.get("caption") or ""
            if chat and text:
                handle(chat, text)
            elif chat:
                send(chat, "ابعت طلبك كتابة.")
        except Exception:
            pass
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass
