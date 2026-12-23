import os, json, time, re, base64
from http.server import BaseHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import HTTPError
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

SYSTEM = """أنت Alfa، مصمم ومبرمج محترف. نفذ طلب المستخدم بالظبط زي ما قاله، من غير ما تنقص منه حاجة.
رد بالعربي وباختصار ومن غير مقدمات.
لو طلب لعبة أو موقع أو تطبيق أو صفحة، اكتب كود HTML كامل في ملف واحد داخل ```html من غير شرح قبل الكود أو بعده، وبالمستوى ده:
- تصميم احترافي حديث، ألوان متناسقة، خطوط حلوة، مسافات مظبوطة، وحركات ناعمة
- يشتغل على الموبايل والكمبيوتر ويتظبط على أي شاشة
- كل زرار وكل خاصية شغالة فعلًا بالجافاسكريبت، ممنوع أزرار شكل بس
- ممنوع كلام مؤقت زي Lorem ipsum أو قريبًا أو TODO، المحتوى كامل وحقيقي
- لو المحتوى عربي خلي الاتجاه RTL والخط عربي واضح
- لو لعبة: مراحل أو نقاط أو فوز وخسارة وإعادة لعب، وتشتغل باللمس والماوس
- لو تطبيق: شكله زي تطبيق موبايل حقيقي بشاشات وتنقل بينها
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

def publish(html):
    if not GH_TOKEN:
        return None, "توكن 【entity-GitHub¦canonical_name=GitHub】 مش موجود في Vercel"
    last = "مشكلة في الاتصال بـ 【entity-GitHub¦canonical_name=GitHub】"
    for attempt in range(2):
        name = f"site-{int(time.time())}-{attempt}.html"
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
                    "Accept": "application/vnd.【entity-github¦canonical_name=GitHub】+json",
                    "Content-Type": "application/json",
                    "User-Agent": "Alfa",
                },
                method="PUT",
            )
            urlopen(req, timeout=20).read()
            return f"{SITE_BASE}/sites/{name}", None
        except HTTPError as e:
            if e.code == 401:
                return None, "التوكن غلط أو اتلصق غلط"
            if e.code == 403:
                return None, "صلاحية Contents مش مفعلة على التوكن"
            if e.code == 404:
                return None, "التوكن مش واصل لملف البوت"
            last = f"【entity-GitHub¦canonical_name=GitHub】 رفض الرفع، كود {e.code}"
        except Exception:
            last = "مشكلة في الاتصال بـ 【entity-GitHub¦canonical_name=GitHub】"
        time.sleep(2)
    return None, last

def ask_once(chat, mid, text, attempt):
    hist = memory.get(chat, [])
    msgs = [{"role": "system", "content": SYSTEM}] + hist + [{"role": "user", "content": text}]
    payload = {
        "models": MODELS,
        "messages": msgs,
        "max_tokens": 5000,
        "temperature": 0.6,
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
                    extra = f"\nالمحاولة {attempt}" if attempt > 1 else ""
                    edit(chat, mid, f"⏳ خطوة 2 من 5\nجاري كتابة الكود...{extra}\nتم استلام {len(reply)} حرف")
                    last = time.time()
    except Exception:
        return None
    return reply.strip() or None

def ask(chat, mid, text):
    for attempt in range(1, 4):
        reply = ask_once(chat, mid, text, attempt)
        if reply and len(reply) > 30:
            hist = memory.get(chat, [])
            hist = (hist + [
                {"role": "user", "content": text},
                {"role": "assistant", "content": reply[:500]},
            ])[-10:]
            memory[chat] = hist
            return reply
        if attempt < 3:
            edit(chat, mid, f"⏳ خطوة 2 من 5\nالمحاولة {attempt} فشلت، بعيدها لوحدي...")
            time.sleep(2)
    return None

def extract_html(reply):
    m = re.search(r"```html\s*(.*?)```", reply, re.S | re.I)
    if m and ("<html" in m.group(1).lower() or "<!doctype" in m.group(1).lower()):
        return m.group(1).strip()
    m = re.search(r"(<!DOCTYPE html.*?</html>)", reply, re.S | re.I)
    if m:
        return m.group(1).strip()
    return None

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
        edit(chat, mid, "الذكاء فشل 3 مرات، جرب بعد شوية.")
        return

    wants_html = re.search(r"موقع|لعبة|لعبه|تطبيق|صفحة|متجر|حاسبة|لعبه|game|website|app", text, re.I)
    html = extract_html(reply)
    if wants_html and not html:
        edit(chat, mid, "⏳ خطوة 2 من 5\nالكود طلع ناقص، بعيد المحاولة...")
        reply2 = ask(chat, mid, text + "\nابعت كود HTML كامل بس داخل ```html من غير أي شرح.")
        if reply2:
            reply = reply2
            html = extract_html(reply)

    if html:
        edit(chat, mid, "⏳ خطوة 3 من 5\nخلصت الكود، بجهز الموقع...")
        edit(chat, mid, "⏳ خطوة 4 من 5\nبرفع الموقع عشان يبقى لينك...")
        url, err = publish(html)
        if url:
            edit(chat, mid, "✅ خطوة 5 من 5\nتم، اللينك بيجهز خلال دقيقة")
            send(chat, url)
        else:
            edit(chat, mid, f"❌ الرفع فشل\nالسبب: {err}")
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
        elif "debug" in q:
            lines = []
            lines.append("توكن GitHub: موجود" if GH_TOKEN else "توكن GitHub: مش موجود")
            if GH_TOKEN:
                lines.append("بيبدأ صح: " + ("أيوه" if GH_TOKEN.startswith("github_pat_") else "لأ"))
                lines.append(f"طوله: {len(GH_TOKEN)}")
                try:
                    req = Request(
                        f"https://api.github.com/repos/{REPO}",
                        headers={
                            "Authorization": f"Bearer {GH_TOKEN}",
                            "Accept": "application/vnd.github+json",
                            "User-Agent": "Alfa",
                        },
                    )
                    urlopen(req, timeout=15).read()
                    lines.append("الوصول لملف البوت: تمام")
                except HTTPError as e:
                    lines.append(f"الوصول لملف البوت: فشل كود {e.code}")
                except Exception:
                    lines.append("الوصول لملف البوت: مشكلة اتصال")
            msg = "\n".join(lines)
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
