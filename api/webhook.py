import os, json, time, re
from http.server import BaseHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.parse import quote, urlparse, parse_qs
from datetime import datetime

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
KEY = os.environ.get("OPENROUTER_KEY", "")
DEV_ID = os.environ.get("DEV_ID", "")

devs = set()
counts = {}
memory = {}
seen = set()

SYSTEM = """أنت Alfa، مساعد ذكاء اصطناعي عربي. رد بالعربي وباختصار ومن غير مقدمات.
تخصصك: ألعاب ومواقع وتطبيقات وكود وإصلاح أخطاء.
لو طلب لعبة أو موقع أو تطبيق ويب، اكتب كود HTML كامل في ملف واحد داخل ```html ويكون جاهز للتشغيل على الموبايل والكمبيوتر، من غير شرح قبل الكود أو بعده.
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

def ask(chat, text):
    hist = memory.get(chat, [])
    msgs = [{"role": "system", "content": SYSTEM}] + hist + [{"role": "user", "content": text}]
    payload = {"models": MODELS, "messages": msgs, "max_tokens": 3500, "temperature": 0.7}
    try:
        req = Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "X-Title": "Alfa"},
        )
        with urlopen(req, timeout=55) as r:
            data = json.loads(r.read())
        reply = data["choices"][0]["message"]["content"].strip()
    except Exception:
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

    tg("sendChatAction", {"chat_id": chat, "action": "typing"})

    if re.search(r"ارسم|صورة|صوره|لوجو|شعار|بوستر", text) and not re.search(r"موقع|لعبة|لعبه|كود|تطبيق", text):
        style = ", logo design, centered, plain background, high quality" if re.search(r"لوجو|شعار", text) else ", detailed, high quality"
        url = "https://image.pollinations.ai/prompt/" + quote(text + style) + f"?width=1024&height=1024&nologo=true&seed={int(time.time()) % 100000}"
        res = tg("sendPhoto", {"chat_id": chat, "photo": url, "caption": "تمام"})
        if not res.get("ok"):
            send(chat, url)
        return

    reply = ask(chat, text)
    if not reply:
        send(chat, "حصلت مشكلة، جرب تاني بعد شوية.")
        return

    m = re.search(r"```html\s*(.*?)```", reply, re.S | re.I)
    if m and ("<html" in m.group(1).lower() or "<!doctype" in m.group(1).lower()):
        before = reply[:m.start()].strip()
        if before:
            send(chat, before[:1000])
        if send_file(chat, m.group(1).strip()):
            send(chat, "الملف جاهز، افتحه في المتصفح.")
        else:
            send(chat, m.group(1).strip())
        return

    send(chat, reply)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        if "setup" in q:
            host = self.headers.get("Host", "kareem-bot.vercel.app")
            res = tg("setWebhook", {"url": f"https://{host}/api/webhook", "drop_pending_updates": True})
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
