import os, json, time, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler

TOKEN = os.environ.get("ANIME_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"
FAMOUS = [("🔴", "Naruto"), ("🔵", "One Piece"),
          ("🟢", "【entity-Attack on Titan¦canonical_name=Attack on Titan】"), ("🟣", "Demon Slayer"),
          ("🟠", "Jujutsu Kaisen"), ("⚫", "Death Note"),
          ("🟡", "Dragon Ball Z"), ("⚪", "【entity-Bleach¦canonical_name=Bleach】"),
          ("🟤", "Hunter x Hunter"), ("🩷", "Spy x Family")]
CACHE = {}

def tg(method, data):
    req = urllib.request.Request(f"{API}/{method}",
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def get_json(url):
    if url in CACHE:
        return CACHE[url]
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AnimeBot/2.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            CACHE[url] = data
            return data
        except Exception:
            if attempt == 0:
                time.sleep(1.2)
            else:
                raise

def yt(query):
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)

def menu(chat):
    rows, row = [], []
    for color, name in FAMOUS:
        row.append({"text": f"{color} {name}", "callback_data": "a:" + name})
        if len(row) == 2:
            rows.append(row); row = []
    if row: rows.append(row)
    rows.append([{"text": "🔍 بحث عن أنمي", "callback_data": "search"}])
    tg("sendMessage", {"chat_id": chat,
        "text": "أهلاً بيك في بوت الأنمي 🍿\nاختار أنمي من القايمة، أو دوس بحث واكتب اسم أي أنمي:",
        "reply_markup": {"inline_keyboard": rows}})

def find_anime(query):
    url = "https://api.jikan.moe/v4/anime?" + urllib.parse.urlencode(
        {"q": query, "limit": 1, "sfw": "true", "order_by": "members", "sort": "desc"})
    data = get_json(url).get("data", [])
    return data[0] if data else None

def anime_by_id(mal_id):
    return get_json(f"https://api.jikan.moe/v4/anime/{mal_id}").get("data")

def title_of(a):
    return a.get("title_english") or a.get("title") or "Anime"

def card(chat, a):
    mal_id = a["mal_id"]
    genres = ", ".join(g["name"] for g in a.get("genres", [])) or "—"
    syn = (a.get("synopsis") or "مفيش وصف متاح.").strip()
    if len(syn) > 500: syn = syn[:500] + "..."
    text = (f"🎬 {title_of(a)}\n"
            f"⭐ التقييم: {a.get('score') or '—'}\n"
            f"📺 الحلقات: {a.get('episodes') or '—'}\n"
            f"📅 السنة: {a.get('year') or '—'}\n"
            f"🏷️ النوع: {genres}\n\n{syn}")
    kb = {"inline_keyboard": [
        [{"text": "🎬 الفيديوهات (5)", "callback_data": f"v:{mal_id}"},
         {"text": "📺 الحلقات", "callback_data": f"eps:{mal_id}:1"}],
        [{"text": "🔍 بحث تاني", "callback_data": "search"},
         {"text": "📋 القايمة", "callback_data": "menu"}]]}
    img = (a.get("images", {}).get("jpg", {}) or {}).get("large_image_url")
    try:
        if not img: raise ValueError("no image")
        tg("sendPhoto", {"chat_id": chat, "photo": img,
                         "caption": text[:1000], "reply_markup": kb})
    except Exception:
        tg("sendMessage", {"chat_id": chat, "text": text, "reply_markup": kb})

def show(chat, query):
    a = find_anime(query)
    if not a:
        tg("sendMessage", {"chat_id": chat,
            "text": f"مش لاقي أنمي بالاسم ده: {query} 😕\nجرّب تكتبه بالإنجليزي."})
        return
    card(chat, a)

def videos(chat, mal_id):
    a = anime_by_id(mal_id)
    title = title_of(a)
    found = []
    try:
        data = get_json(f"https://api.jikan.moe/v4/anime/{mal_id}/videos").get("data", {})
        for item in (data.get("promo") or []) + (data.get("music_videos") or []):
            url = (item.get("trailer") or {}).get("youtube_url") or item.get("video", {}).get("youtube_url")
            if url and url not in [u for _, u in found]:
                found.append(((item.get("title") or "فيديو")[:35], url))
            if len(found) >= 5: break
    except Exception:
        pass
    fillers = [("التريلر الرسمي", f"{title} official trailer"),
               ("أغنية البداية", f"{title} opening"),
               ("أغنية النهاية", f"{title} ending"),
               ("أحلى اللحظات", f"{title} best moments"),
               ("معاينة الحلقة الأولى", f"{title} episode 1 preview")]
    for label, q in fillers:
        if len(found) >= 5: break
        found.append((label, yt(q)))
    rows = [[{"text": f"▶️ {i+1} - {label}", "url": url}]
            for i, (label, url) in enumerate(found[:5])]
    rows.append([{"text": "📺 الحلقات", "callback_data": f"eps:{mal_id}:1"},
                 {"text": "📋 القايمة", "callback_data": "menu"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"🎬 فيديوهات {title}\nدوس على أي فيديو وهيفتح على طول:",
        "reply_markup": {"inline_keyboard": rows}})

def episodes(chat, mal_id, start):
    a = anime_by_id(mal_id)
    total = a.get("episodes") or (start + 4)
    end = min(start + 4, total)
    rows = [[{"text": f"📺 الحلقة {ep}", "callback_data": f"e:{mal_id}:{ep}"}]
            for ep in range(start, end + 1)]
    nav = []
    if start > 1:
        nav.append({"text": "⬅️ اللي قبلها", "callback_data": f"eps:{mal_id}:{start-5}"})
    if end < total:
        nav.append({"text": "اللي بعدها ➡️", "callback_data": f"eps:{mal_id}:{end+1}"})
    if nav: rows.append(nav)
    rows.append([{"text": "🎬 الفيديوهات", "callback_data": f"v:{mal_id}"},
                 {"text": "📋 القايمة", "callback_data": "menu"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"📺 حلقات {title_of(a)}\nاختار حلقة:",
        "reply_markup": {"inline_keyboard": rows}})

def episode(chat, mal_id, ep):
    a = anime_by_id(mal_id)
    title = title_of(a)
    info = ""
    try:
        d = get_json(f"https://api.jikan.moe/v4/anime/{mal_id}/episodes/{ep}").get("data", {})
        if d.get("title"): info += f"\n📌 اسم الحلقة: {d['title']}"
        if d.get("score"): info += f"\n⭐ تقييمها: {d['score']}"
        if d.get("synopsis"): info += f"\n\n{d['synopsis'][:500]}"
    except Exception:
        pass
    rows = [[{"text": "▶️ شوف فيديو الحلقة",
              "url": yt(f"{title} episode {ep} official preview")}],
            [{"text": "⬅️ الحلقة اللي قبلها", "callback_data": f"e:{mal_id}:{ep-1}"},
             {"text": "الحلقة اللي بعدها ➡️", "callback_data": f"e:{mal_id}:{ep+1}"}],
            [{"text": "📺 كل الحلقات", "callback_data": f"eps:{mal_id}:1"},
             {"text": "📋 القايمة", "callback_data": "menu"}]]
    if ep <= 1: rows[1] = rows[1][1:]
    tg("sendMessage", {"chat_id": chat,
        "text": f"📺 {title} - الحلقة {ep}{info}",
        "reply_markup": {"inline_keyboard": rows}})

def handle(u):
    if "callback_query" in u:
        cq = u["callback_query"]
        chat = cq["message"]["chat"]["id"]
        data = cq.get("data", "")
        try: tg("answerCallbackQuery", {"callback_query_id": cq["id"]})
        except Exception: pass
        if data == "menu": menu(chat)
        elif data == "search":
            tg("sendMessage", {"chat_id": chat,
                "text": "اكتب اسم الأنمي اللي عايز تبحث عنه ✍️"})
        elif data.startswith("a:"): show(chat, data[2:])
        elif data.startswith("v:"): videos(chat, int(data[2:]))
        elif data.startswith("eps:"):
            _, mal_id, start = data.split(":")
            episodes(chat, int(mal_id), int(start))
        elif data.startswith("e:"):
            _, mal_id, ep = data.split(":")
            episode(chat, int(mal_id), int(ep))
        return
    msg = u.get("message") or {}
    chat = (msg.get("chat") or {}).get("id")
    text = (msg.get("text") or "").strip()
    if not chat or not text: return
    if text.startswith("/start") or text.startswith("/menu"):
        menu(chat)
    else:
        show(chat, text)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = "بوت الأنمي شغال ✅"
        if "setup=1" in self.path:
            try:
                tg("setWebhook", {"url": "https://kareem-bot.vercel.app/api/anime"})
                body = "تم ربط بوت الأنمي تمام ✅"
            except Exception as e:
                body = f"حصلت مشكلة في الربط: {e}"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        update = {}
        try:
            length = int(self.headers.get("Content-Length", 0))
            update = json.loads(self.rfile.read(length) or b"{}")
            handle(update)
        except Exception as e:
            try:
                chat = ((update.get("message") or update.get("callback_query", {})
                         .get("message") or {}).get("chat") or {}).get("id")
                if chat:
                    tg("sendMessage", {"chat_id": chat,
                        "text": f"حصلت مشكلة: {type(e).__name__}، جرّب تاني بعد ثواني"})
            except Exception:
                pass
        self.send_response(200); self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass
