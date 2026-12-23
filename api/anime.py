import os, json, html, urllib.request, urllib.parse, urllib.error
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

TOKEN = os.environ.get("ANIME_TOKEN", "")
BASE = os.environ.get("BASE_URL", "https://kareem-bot.vercel.app")
JIKAN = "https://api.jikan.moe/v4"

FAMOUS = [
    ("🏴‍☠️ One Piece", 21), ("🍥 Naruto", 20),
    ("⚔️ 【entity-Attack on Titan¦canonical_name=Attack on Titan】", 16498), ("🔥 Demon Slayer", 38000),
    ("👁️ Jujutsu Kaisen", 40748), ("📓 Death Note", 1535),
    ("🦾 Fullmetal Alchemist", 5114), ("🎣 Hunter x Hunter", 11061),
    ("🗡️ 【entity-Bleach¦canonical_name=Bleach】", 269), ("🐉 Dragon Ball Z", 813),
]

def tg(method, data):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/{method}",
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except Exception:
        return {}

def jikan(path):
    req = urllib.request.Request(JIKAN + path,
        headers={"User-Agent": "AlfaAnimeBot/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())

def home_keyboard():
    rows = []
    for i in range(0, len(FAMOUS), 2):
        rows.append([{"text": name, "callback_data": f"id:{mid}"}
                     for name, mid in FAMOUS[i:i+2]])
    rows.append([{"text": "🔎 Search | ابحث عن أنمي",
                  "callback_data": "search"}])
    return {"inline_keyboard": rows}

def send_home(chat):
    tg("sendMessage", {"chat_id": chat,
        "text": "🎌 أهلًا بيك في بوت الأنمي\n\nاختار أنمي من المشهورين دول، أو دوس Search وابحث عن أي أنمي تاني:",
        "reply_markup": home_keyboard()})

def search_anime(chat, query):
    tg("sendMessage", {"chat_id": chat, "text": f"🔎 بدور على: {query} ..."})
    try:
        q = urllib.parse.quote(query)
        data = jikan(f"/anime?q={q}&limit=8&sfw=true&order_by=popularity&sort=asc")
        results = data.get("data", [])
    except Exception:
        results = []
    if not results:
        tg("sendMessage", {"chat_id": chat,
            "text": "❌ ملقيتش أنمي بالاسم ده، جرب تكتبه بالإنجليزي.",
            "reply_markup": home_keyboard()})
        return
    rows = []
    for a in results:
        year = a.get("year") or ""
        title = a.get("title_english") or a.get("title", "?")
        rows.append([{"text": f"{title} ({year})"[:60],
                      "callback_data": f"id:{a['mal_id']}"}])
    rows.append([{"text": "🔙 القائمة الرئيسية", "callback_data": "home"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"🎌 نتائج البحث عن: {query}\nاختار واحد:",
        "reply_markup": {"inline_keyboard": rows}})

def show_anime(chat, mal_id):
    try:
        a = jikan(f"/anime/{mal_id}/full").get("data", {})
    except Exception:
        a = {}
    if not a:
        tg("sendMessage", {"chat_id": chat, "text": "❌ حصلت مشكلة، جرب تاني.",
                           "reply_markup": home_keyboard()})
        return
    title = a.get("title_english") or a.get("title", "?")
    genres = "، ".join(g["name"] for g in a.get("genres", [])) or "-"
    synopsis = (a.get("synopsis") or "لا توجد قصة.").replace("[Written by MAL Rewrite]", "").strip()
    caption = (
        f"🎌 <b>{html.escape(title)}</b>\n"
        f"⭐ التقييم: {a.get('score') or '-'}\n"
        f"📺 الحلقات: {a.get('episodes') or 'لسه شغال'}\n"
        f"📌 الحالة: {a.get('status') or '-'}\n"
        f"📅 السنة: {a.get('year') or '-'}\n"
        f"🏷️ التصنيف: {html.escape(genres)}\n\n"
        f"📖 {html.escape(synopsis[:600])}")
    rows = []
    trailer = (a.get("trailer") or {}).get("url")
    if trailer:
        rows.append([{"text": "▶️ شوف التريلر", "url": trailer}])
    for s in (a.get("streaming") or [])[:3]:
        rows.append([{"text": f"📺 اتفرج على {s['name']}", "url": s["url"]}])
    rows.append([{"text": "📋 قائمة الحلقات",
                  "callback_data": f"eps:{mal_id}:1"}])
    rows.append([{"text": "🔎 بحث جديد", "callback_data": "search"},
                 {"text": "🔙 القائمة", "callback_data": "home"}])
    photo = (((a.get("images") or {}).get("jpg") or {}).get("large_image_url"))
    if photo:
        tg("sendPhoto", {"chat_id": chat, "photo": photo,
            "caption": caption[:1024], "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": rows}})
    else:
        tg("sendMessage", {"chat_id": chat, "text": caption,
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": rows}})

def show_episodes(chat, mal_id, page):
    try:
        data = jikan(f"/anime/{mal_id}/episodes?page={page}")
        eps = data.get("data", [])
        has_next = data.get("pagination", {}).get("has_next_page", False)
    except Exception:
        eps, has_next = [], False
    if not eps:
        tg("sendMessage", {"chat_id": chat,
            "text": "❌ مفيش قائمة حلقات للأنمي ده.",
            "reply_markup": home_keyboard()})
        return
    lines = [f"📋 الحلقات، صفحة {page}:\n"]
    for e in eps:
        lines.append(f"{e.get('mal_id')}. {e.get('title') or 'بدون عنوان'}")
    nav = []
    if page > 1:
        nav.append({"text": "⬅️ اللي قبلها",
                    "callback_data": f"eps:{mal_id}:{page-1}"})
    if has_next:
        nav.append({"text": "اللي بعدها ➡️",
                    "callback_data": f"eps:{mal_id}:{page+1}"})
    rows = ([nav] if nav else []) + [[
        {"text": "🔙 رجوع للأنمي", "callback_data": f"id:{mal_id}"},
        {"text": "🏠 القائمة", "callback_data": "home"}]]
    tg("sendMessage", {"chat_id": chat, "text": "\n".join(lines)[:4000],
                       "reply_markup": {"inline_keyboard": rows}})

def handle(update):
    if "callback_query" in update:
        cq = update["callback_query"]
        chat = cq["message"]["chat"]["id"]
        data = cq.get("data", "")
        tg("answerCallbackQuery", {"callback_query_id": cq["id"]})
        if data == "home":
            send_home(chat)
        elif data == "search":
            tg("sendMessage", {"chat_id": chat,
                "text": "🔎 اكتب اسم الأنمي اللي عايزه وابعت، مثال: One Piece"})
        elif data.startswith("id:"):
            show_anime(chat, data[3:])
        elif data.startswith("eps:"):
            _, mid, page = data.split(":")
            show_episodes(chat, mid, int(page))
        return
    msg = update.get("message") or {}
    chat = (msg.get("chat") or {}).get("id")
    text = (msg.get("text") or "").strip()
    if not chat or not text:
        return
    if text.startswith("/start") or text.startswith("/menu"):
        send_home(chat)
    elif text.startswith("/search"):
        name = text[7:].strip()
        if name:
            search_anime(chat, name)
        else:
            tg("sendMessage", {"chat_id": chat,
                "text": "🔎 اكتب اسم الأنمي اللي عايزه وابعت."})
    else:
        search_anime(chat, text)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        qs = parse_qs(urlparse(self.path).query)
        if "setup" in qs:
            if not TOKEN:
                body = "ضيف ANIME_TOKEN في Vercel الأول وبعدين اعمل Redeploy"
            else:
                r = tg("setWebhook", {"url": BASE + "/api/anime"})
                body = "تم ربط بوت الأنمي تمام ✅" if r.get("ok") else f"فشل الربط: {r}"
        else:
            body = "Anime bot is running 🎌"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            update = json.loads(self.rfile.read(length) or b"{}")
            handle(update)
        except Exception:
            pass
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")
