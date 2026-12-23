import os, json, re, time, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler

TOKEN = os.environ.get("ANIME_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"
FAMOUS = [("🔴", "Naruto", 20), ("🔵", "One Piece", 21),
          ("🟢", "【entity-Attack on Titan¦canonical_name=Attack on Titan】", 16498), ("🟣", "Demon Slayer", 101922),
          ("🟠", "Jujutsu Kaisen", 113415), ("⚫", "Death Note", 1535),
          ("🟡", "Dragon Ball Z", 813), ("⚪", "【entity-Bleach¦canonical_name=Bleach】", 269),
          ("🟤", "Hunter x Hunter", 11061), ("🩷", "Spy x Family", 140960)]
CACHE = {}
QUERY = """
query ($id: Int, $search: String) {
  Media(id: $id, search: $search, type: ANIME) {
    id
    title { english romaji }
    coverImage { extraLarge large }
    averageScore episodes seasonYear genres
    description(asHtml: false)
    trailer { id site }
    streamingEpisodes { title thumbnail url }
  }
}
"""

def tg(method, data):
    req = urllib.request.Request(f"{API}/{method}",
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def fetch_anime(anime_id=None, search=None):
    key = anime_id or search
    if key in CACHE:
        return CACHE[key]
    variables = {"id": anime_id} if anime_id else {"search": search}
    body = json.dumps({"query": QUERY, "variables": variables}).encode()
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request("https://graphql.anilist.co", data=body,
                headers={"Content-Type": "application/json",
                         "Accept": "application/json",
                         "User-Agent": "AnimeBot/3.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            media = (data.get("data") or {}).get("Media")
            if media:
                CACHE[key] = media
                CACHE[media["id"]] = media
            return media
        except Exception as e:
            last = e
            time.sleep(1)
    raise last

def yt(query):
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)

def title_of(a):
    t = a.get("title") or {}
    return t.get("english") or t.get("romaji") or "Anime"

def menu(chat):
    rows, row = [], []
    for color, name, anime_id in FAMOUS:
        row.append({"text": f"{color} {name}", "callback_data": f"a:{anime_id}"})
        if len(row) == 2:
            rows.append(row); row = []
    if row: rows.append(row)
    rows.append([{"text": "🔍 بحث عن أنمي", "callback_data": "search"}])
    tg("sendMessage", {"chat_id": chat,
        "text": "أهلاً بيك في بوت الأنمي 🍿\nاختار أنمي من القايمة، أو دوس بحث واكتب اسم أي أنمي:",
        "reply_markup": {"inline_keyboard": rows}})

def card(chat, a):
    anime_id = a["id"]
    score = a.get("averageScore")
    score = f"{score / 10:.1f}" if score else "—"
    genres = ", ".join(a.get("genres") or []) or "—"
    syn = re.sub(r"<[^>]+>", "", a.get("description") or "مفيش وصف متاح.").strip()
    if len(syn) > 500: syn = syn[:500] + "..."
    text = (f"🎬 {title_of(a)}\n"
            f"⭐ التقييم: {score}\n"
            f"📺 الحلقات: {a.get('episodes') or '—'}\n"
            f"📅 السنة: {a.get('seasonYear') or '—'}\n"
            f"🏷️ النوع: {genres}\n\n{syn}")
    kb = {"inline_keyboard": [
        [{"text": "🎬 الفيديوهات (5)", "callback_data": f"v:{anime_id}"},
         {"text": "📺 الحلقات", "callback_data": f"eps:{anime_id}:1"}],
        [{"text": "🔍 بحث تاني", "callback_data": "search"},
         {"text": "📋 القايمة", "callback_data": "menu"}]]}
    cover = a.get("coverImage") or {}
    img = cover.get("extraLarge") or cover.get("large")
    try:
        if not img: raise ValueError("no image")
        tg("sendPhoto", {"chat_id": chat, "photo": img,
                         "caption": text[:1000], "reply_markup": kb})
    except Exception:
        tg("sendMessage", {"chat_id": chat, "text": text, "reply_markup": kb})

def show_search(chat, query):
    a = fetch_anime(search=query)
    if not a:
        tg("sendMessage", {"chat_id": chat,
            "text": f"مش لاقي أنمي بالاسم ده: {query} 😕\nجرّب تكتبه بالإنجليزي."})
        return
    card(chat, a)

def videos(chat, anime_id):
    a = fetch_anime(anime_id=anime_id)
    title = title_of(a)
    found = []
    trailer = a.get("trailer") or {}
    if trailer.get("site") == "youtube" and trailer.get("id"):
        found.append(("التريلر الرسمي 🎬",
                      f"https://www.youtube.com/watch?v={trailer['id']}"))
    fillers = [("أغنية البداية 🎵", f"{title} opening"),
               ("أغنية النهاية 🎶", f"{title} ending"),
               ("أحلى اللحظات 🔥", f"{title} best moments"),
               ("معاينة الحلقة الأولى 📺", f"{title} episode 1 preview"),
               ("تريلر تاني 🎬", f"{title} official trailer")]
    for label, q in fillers:
        if len(found) >= 5: break
        found.append((label, yt(q)))
    rows = [[{"text": f"▶️ {i+1} - {label}", "url": url}]
            for i, (label, url) in enumerate(found[:5])]
    rows.append([{"text": "📺 الحلقات", "callback_data": f"eps:{anime_id}:1"},
                 {"text": "📋 القايمة", "callback_data": "menu"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"🎬 فيديوهات {title}\nدوس على أي فيديو وهيفتح على طول:",
        "reply_markup": {"inline_keyboard": rows}})

def episodes(chat, anime_id, start):
    a = fetch_anime(anime_id=anime_id)
    total = a.get("episodes") or (start + 4)
    end = min(start + 4, total)
    rows = [[{"text": f"📺 الحلقة {ep}", "callback_data": f"e:{anime_id}:{ep}"}]
            for ep in range(start, end + 1)]
    nav = []
    if start > 1:
        nav.append({"text": "⬅️ اللي قبلها", "callback_data": f"eps:{anime_id}:{start-5}"})
    if end < total:
        nav.append({"text": "اللي بعدها ➡️", "callback_data": f"eps:{anime_id}:{end+1}"})
    if nav: rows.append(nav)
    rows.append([{"text": "🎬 الفيديوهات", "callback_data": f"v:{anime_id}"},
                 {"text": "📋 القايمة", "callback_data": "menu"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"📺 حلقات {title_of(a)}\nاختار حلقة:",
        "reply_markup": {"inline_keyboard": rows}})

def episode(chat, anime_id, ep):
    a = fetch_anime(anime_id=anime_id)
    title = title_of(a)
    total = a.get("episodes") or ep
    info, video_url = "", yt(f"{title} episode {ep} official preview")
    streams = a.get("streamingEpisodes") or []
    if 1 <= ep <= len(streams):
        s = streams[ep - 1]
        if s.get("title"): info = f"\n📌 {s['title']}"
        if s.get("url"): video_url = s["url"]
    rows = [[{"text": "▶️ شوف فيديو الحلقة", "url": video_url}]]
    nav = []
    if ep > 1:
        nav.append({"text": "⬅️ اللي قبلها", "callback_data": f"e:{anime_id}:{ep-1}"})
    if ep < total:
        nav.append({"text": "اللي بعدها ➡️", "callback_data": f"e:{anime_id}:{ep+1}"})
    if nav: rows.append(nav)
    rows.append([{"text": "📺 كل الحلقات", "callback_data": f"eps:{anime_id}:1"},
                 {"text": "📋 القايمة", "callback_data": "menu"}])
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
        elif data.startswith("a:"):
            card(chat, fetch_anime(anime_id=int(data[2:])))
        elif data.startswith("v:"): videos(chat, int(data[2:]))
        elif data.startswith("eps:"):
            _, anime_id, start = data.split(":")
            episodes(chat, int(anime_id), int(start))
        elif data.startswith("e:"):
            _, anime_id, ep = data.split(":")
            episode(chat, int(anime_id), int(ep))
        return
    msg = u.get("message") or {}
    chat = (msg.get("chat") or {}).get("id")
    text = (msg.get("text") or "").strip()
    if not chat or not text: return
    if text.startswith("/start") or text.startswith("/menu"):
        menu(chat)
    else:
        show_search(chat, text)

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
