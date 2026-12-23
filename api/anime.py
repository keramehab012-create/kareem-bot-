import os, json, re, time, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler

TOKEN = os.environ.get("ANIME_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"
FAMOUS = [("🔴", "Naruto", 20), ("🔵", "One Piece", 21),
          ("🟢", " 【entity-Attack on Titan¦canonical_name=Attack on Titan】", 16498), ("🟣", "Demon Slayer", 101922),
          ("🟠", "Jujutsu Kaisen", 113415), ("⚫", "Death Note", 1535),
          ("🟡", "Dragon Ball Z", 813), ("⚪", " 【entity-Bleach¦canonical_name=Bleach】", 269),
          ("🟤", "Hunter x Hunter", 11061), ("🩷", "Spy x Family", 140960)]
CUSTOM = {20: ["bH22wPjzj04", "r_5qK9bFdcY", "yRIbwoLjC_E", "yl5xEWjtnG0",
               "Br3uO96lNkw", "btCB_Kd0NDE", "J3Th1jKjRgk", "EucqxCDluWE",
               "FfQ1g0e61JA", "aUJUExzOTr0", "PRsnygC9LSc", "MUfxnFnckIk",
               "Llr2dcd-VBo", "ICe93nQMydg", "wPiAsiFqfk8", "ph42qJkBFRo",
               "qgfO3s_gqj8", "7mllzsNj290", "qXLalmJuObk"]}
EPISODE_LINKS = {
    20: ["https://www.youtube.com/results?search_query=Naruto+Episode+1",
         "https://www.youtube.com/results?search_query=Naruto+Episode+2",
         "https://www.youtube.com/results?search_query=Naruto+Episode+3",
         "https://www.youtube.com/results?search_query=Naruto+Episode+4",
         "https://www.youtube.com/results?search_query=Naruto+Episode+5"],
    21: ["https://www.youtube.com/results?search_query=One+Piece+Episode+1",
         "https://www.youtube.com/results?search_query=One+Piece+Episode+2",
         "https://www.youtube.com/results?search_query=One+Piece+Episode+3",
         "https://www.youtube.com/results?search_query=One+Piece+Episode+4",
         "https://www.youtube.com/results?search_query=One+Piece+Episode+5"],
    16498: ["https://www.youtube.com/results?search_query=Attack+on+Titan+Episode+1",
            "https://www.youtube.com/results?search_query=Attack+on+Titan+Episode+2",
            "https://www.youtube.com/results?search_query=Attack+on+Titan+Episode+3",
            "https://www.youtube.com/results?search_query=Attack+on+Titan+Episode+4",
            "https://www.youtube.com/results?search_query=Attack+on+Titan+Episode+5"],
    101922: ["https://www.youtube.com/results?search_query=Demon+Slayer+Episode+1",
             "https://www.youtube.com/results?search_query=Demon+Slayer+Episode+2",
             "https://www.youtube.com/results?search_query=Demon+Slayer+Episode+3",
             "https://www.youtube.com/results?search_query=Demon+Slayer+Episode+4",
             "https://www.youtube.com/results?search_query=Demon+Slayer+Episode+5"],
    113415: ["https://www.youtube.com/results?search_query=Jujutsu+Kaisen+Episode+1",
             "https://www.youtube.com/results?search_query=Jujutsu+Kaisen+Episode+2",
             "https://www.youtube.com/results?search_query=Jujutsu+Kaisen+Episode+3",
             "https://www.youtube.com/results?search_query=Jujutsu+Kaisen+Episode+4",
             "https://www.youtube.com/results?search_query=Jujutsu+Kaisen+Episode+5"],
    1535: ["", "", "", "", ""],    # Death Note
    813: ["", "", "", "", ""],     # Dragon Ball Z
    269: ["", "", "", "", ""],     # 【entity-Bleach¦canonical_name=Bleach】
    11061: ["", "", "", "", ""],   # Hunter x Hunter
    140960: ["", "", "", "", ""],  # Spy x Family
}
SONG_LINKS = {
    20: "https://www.youtube.com/results?search_query=Naruto+Opening+1+Rocks",
    21: "https://www.youtube.com/results?search_query=One+Piece+Opening+1+We+Are",
    16498: "https://www.youtube.com/results?search_query=Attack+on+Titan+Opening+1+Guren+no+Yumiya",
    101922: "https://www.youtube.com/results?search_query=Demon+Slayer+Opening+1+Gurenge",
    113415: "https://www.youtube.com/results?search_query=Jujutsu+Kaisen+Opening+1+Kaikai+Kitan",
    1535: "", 813: "", 269: "", 11061: "", 140960: "",
}
SEARCHES = [("أغنية البداية 🎵", "{title} opening"),
            ("أغنية النهاية 🎶", "{title} ending"),
            ("أحلى اللحظات 🔥", "{title} best moments"),
            ("معاينة الحلقة الأولى 📺", "{title} episode 1 preview"),
            ("التريلر الرسمي 🎬", "{title} official trailer")]
OFFICIAL = ["crunchyroll", "netflix", "viz", "muse", "ani-one",
            "toei", "aniplex", "bandai", "kadokawa"]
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
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def normalize_url(link):
    link = (link or "").strip()
    if not link:
        return ""
    if link.startswith("http"):
        return link
    return f"https://www.youtube.com/watch?v={link}"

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
                         "User-Agent": "AnimeBot/8.0"})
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

def yt_title(vid):
    key = "title:" + vid
    if key in CACHE:
        return CACHE[key]
    title = "فيديو"
    try:
        url = "https://www.youtube.com/oembed?format=json&url=" + \
              urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}")
        req = urllib.request.Request(url, headers={"User-Agent": "AnimeBot/8.0"})
        with urllib.request.urlopen(req, timeout=7) as r:
            title = json.load(r).get("title") or title
    except Exception:
        pass
    CACHE[key] = title
    return title

def yt_search(query):
    if query in CACHE:
        return CACHE[query]
    q = urllib.parse.quote(query)
    sources = [
        f"https://pipedapi.kavin.rocks/search?q={q}&filter=videos",
        f"https://pipedapi.adminforge.de/search?q={q}&filter=videos",
        f"https://api.piped.yt/search?q={q}&filter=videos",
        f"https://inv.nadeko.net/api/v1/search?q={q}&type=video",
        f"https://invidious.nerdvpn.de/api/v1/search?q={q}&type=video",
    ]
    best, best_score = None, -1
    for url in sources:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AnimeBot/8.0"})
            with urllib.request.urlopen(req, timeout=7) as r:
                data = json.load(r)
            items = data.get("items", []) if isinstance(data, dict) else data
            for item in items[:10]:
                vid = item.get("videoId")
                if not vid and item.get("url", "").startswith("/watch?v="):
                    vid = item["url"].split("v=")[1].split("&")[0]
                if not vid:
                    continue
                dur = item.get("duration") or item.get("lengthSeconds") or 0
                author = (item.get("uploaderName") or item.get("author") or "").lower()
                score = 0
                if any(name in author for name in OFFICIAL): score += 5
                if 30 <= dur <= 600: score += 3
                if score > best_score:
                    best, best_score = vid, score
            if best:
                break
        except Exception:
            continue
    if not best:
        try:
            url = "https://www.youtube.com/results?search_query=" + \
                  urllib.parse.quote_plus(query)
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0",
                "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=10) as r:
                html = r.read().decode("utf-8", "ignore")
            ids = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', html)
            if ids:
                best = ids[0]
        except Exception:
            pass
    if best:
        CACHE[query] = best
    return best

def resolve_link(link):
    if "results?search_query=" in link:
        query = urllib.parse.unquote_plus(
            link.split("search_query=", 1)[1].split("&")[0])
        vid = yt_search(query)
        if vid:
            return f"https://www.youtube.com/watch?v={vid}"
    return link

def vid_from_url(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else None

def direct_stream(vid):
    piped = ["https://pipedapi.kavin.rocks",
             "https://pipedapi.adminforge.de",
             "https://api.piped.yt"]
    for base in piped:
        try:
            req = urllib.request.Request(f"{base}/streams/{vid}",
                headers={"User-Agent": "AnimeBot/8.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.load(r)
            duration = data.get("duration") or 0
            target = 240 if duration > 240 else 360
            candidates = []
            for s in data.get("videoStreams") or []:
                if s.get("videoOnly") or not s.get("url"):
                    continue
                fmt = ((s.get("mimeType") or "") + " " +
                       (s.get("format") or "")).lower()
                if "mp4" not in fmt and "mpeg_4" not in fmt:
                    continue
                height = int(re.sub(r"\D", "", s.get("quality") or "") or 0)
                candidates.append((abs(height - target), s["url"]))
            if candidates:
                return sorted(candidates)[0][1]
        except Exception:
            continue
    invidious = ["https://inv.nadeko.net",
                 "https://invidious.nerdvpn.de"]
    for base in invidious:
        try:
            req = urllib.request.Request(
                f"{base}/api/v1/videos/{vid}?fields=formatStreams,lengthSeconds",
                headers={"User-Agent": "AnimeBot/8.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.load(r)
            duration = data.get("lengthSeconds") or 0
            target = 240 if duration > 240 else 360
            candidates = []
            for s in data.get("formatStreams") or []:
                if s.get("container") != "mp4" or not s.get("url"):
                    continue
                height = int(re.sub(r"\D", "",
                             s.get("qualityLabel") or "") or 0)
                candidates.append((abs(height - target), s["url"]))
            if candidates:
                return sorted(candidates)[0][1]
        except Exception:
            continue
    return None

def send_video(chat, heading, query=None, url=None, kb=None):
    if not url and query:
        vid = yt_search(query)
        if vid:
            url = f"https://www.youtube.com/watch?v={vid}"
    if url:
        vid = vid_from_url(url)
        if vid:
            stream = direct_stream(vid)
            if stream:
                try:
                    data = {"chat_id": chat, "video": stream,
                            "caption": heading[:1000],
                            "supports_streaming": True}
                    if kb: data["reply_markup"] = kb
                    tg("sendVideo", data)
                    return
                except Exception:
                    pass
        data = {"chat_id": chat, "text": f"{heading}\n{url}",
                "disable_web_page_preview": False}
        if kb: data["reply_markup"] = kb
        tg("sendMessage", data)
    else:
        search_url = "https://www.youtube.com/results?search_query=" + \
                     urllib.parse.quote(query or heading)
        tg("sendMessage", {"chat_id": chat,
            "text": f"{heading}\nدوس الزرار وهيفتح الفيديو:",
            "reply_markup": {"inline_keyboard": [[
                {"text": "▶️ شوف الفيديو", "url": search_url}]]}})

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
        [{"text": "🎬 الفيديوهات", "callback_data": f"v:{anime_id}"},
         {"text": "📺 الحلقات", "callback_data": f"eps:{anime_id}:1"}],
        [{"text": "🎵 الأغاني", "callback_data": f"s:{anime_id}"},
         {"text": "📋 القايمة", "callback_data": "menu"}],
        [{"text": "🔍 بحث تاني", "callback_data": "search"}]]}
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

def videos(chat, anime_id, page=0):
    a = fetch_anime(anime_id=anime_id)
    title = title_of(a)
    if anime_id in CUSTOM:
        vids = CUSTOM[anime_id]
        start = page * 5
        rows = []
        for idx in range(start, min(start + 5, len(vids))):
            label = yt_title(vids[idx])[:38]
            rows.append([{"text": f"▶️ {idx+1} - {label}",
                          "callback_data": f"c:{anime_id}:{idx}"}])
        nav = []
        if page > 0:
            nav.append({"text": "⬅️ اللي قبلها",
                        "callback_data": f"v:{anime_id}:{page-1}"})
        if start + 5 < len(vids):
            nav.append({"text": "اللي بعدها ➡️",
                        "callback_data": f"v:{anime_id}:{page+1}"})
        if nav: rows.append(nav)
        rows.append([{"text": "📺 الحلقات", "callback_data": f"eps:{anime_id}:1"},
                     {"text": "🎵 الأغاني", "callback_data": f"s:{anime_id}"}])
        rows.append([{"text": "📋 القايمة", "callback_data": "menu"}])
        tg("sendMessage", {"chat_id": chat,
            "text": f"🎬 فيديوهات {title} اللي اخترتها بنفسك ({len(vids)} فيديو)\n"
                    f"صفحة {page+1}، دوس على أي فيديو وهيظهرلك جوه الشات:",
            "reply_markup": {"inline_keyboard": rows}})
        return
    trailer = a.get("trailer") or {}
    rows = []
    if trailer.get("site") == "youtube" and trailer.get("id"):
        rows.append([{"text": "▶️ 1 - التريلر الرسمي 🎬",
                      "callback_data": f"t:{anime_id}"}])
        picks = [0, 1, 2, 3]
    else:
        picks = [4, 0, 1, 2, 3]
    for i in picks:
        rows.append([{"text": f"▶️ {len(rows)+1} - {SEARCHES[i][0]}",
                      "callback_data": f"w:{anime_id}:{i}"}])
    rows.append([{"text": "📺 الحلقات", "callback_data": f"eps:{anime_id}:1"},
                 {"text": "🎵 الأغاني", "callback_data": f"s:{anime_id}"}])
    rows.append([{"text": "📋 القايمة", "callback_data": "menu"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"🎬 فيديوهات {title}\nدوس على أي فيديو وهيظهرلك جوه الشات:",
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
                 {"text": "🎵 الأغاني", "callback_data": f"s:{anime_id}"}])
    rows.append([{"text": "📋 القايمة", "callback_data": "menu"}])
    tg("sendMessage", {"chat_id": chat,
        "text": f"📺 حلقات {title_of(a)}\nاختار حلقة:",
        "reply_markup": {"inline_keyboard": rows}})

def episode(chat, anime_id, ep):
    a = fetch_anime(anime_id=anime_id)
    title = title_of(a)
    total = a.get("episodes") or ep
    links = EPISODE_LINKS.get(anime_id) or []
    link = resolve_link(normalize_url(links[ep - 1])) \
        if 1 <= ep <= len(links) and links[ep - 1] else ""
    info = ""
    streams = a.get("streamingEpisodes") or []
    if 1 <= ep <= len(streams) and streams[ep - 1].get("title"):
        info = f"\n📌 {streams[ep - 1]['title']}"
    rows = []
    if not link:
        rows.append([{"text": "▶️ شوف فيديو الحلقة هنا",
                      "callback_data": f"p:{anime_id}:{ep}"}])
    nav = []
    if ep > 1:
        nav.append({"text": "⬅️ اللي قبلها", "callback_data": f"e:{anime_id}:{ep-1}"})
    if ep < total:
        nav.append({"text": "اللي بعدها ➡️", "callback_data": f"e:{anime_id}:{ep+1}"})
    if nav: rows.append(nav)
    rows.append([{"text": "📺 كل الحلقات", "callback_data": f"eps:{anime_id}:1"},
                 {"text": "🎵 الأغاني", "callback_data": f"s:{anime_id}"}])
    rows.append([{"text": "📋 القايمة", "callback_data": "menu"}])
    kb = {"inline_keyboard": rows}
    if link:
        send_video(chat, f"📺 {title} - الحلقة {ep}{info}", url=link, kb=kb)
    else:
        tg("sendMessage", {"chat_id": chat,
            "text": f"📺 {title} - الحلقة {ep}{info}",
            "reply_markup": kb})

def song(chat, anime_id):
    a = fetch_anime(anime_id=anime_id)
    title = title_of(a)
    raw = SONG_LINKS.get(anime_id, "")
    link = resolve_link(normalize_url(raw)) if raw else ""
    kb = {"inline_keyboard": [
        [{"text": "📺 الحلقات", "callback_data": f"eps:{anime_id}:1"},
         {"text": "🎬 الفيديوهات", "callback_data": f"v:{anime_id}"}],
        [{"text": "📋 القايمة", "callback_data": "menu"}]]}
    if link:
        send_video(chat, f"🎵 أغنية {title}", url=link, kb=kb)
    else:
        send_video(chat, f"🎵 أغنية {title}",
                   query=f"{title} opening", kb=kb)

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
        elif data.startswith("v:"):
            parts = data.split(":")
            videos(chat, int(parts[1]),
                   int(parts[2]) if len(parts) > 2 else 0)
        elif data.startswith("c:"):
            _, anime_id, idx = data.split(":")
            vid = CUSTOM[int(anime_id)][int(idx)]
            send_video(chat, f"🎬 {yt_title(vid)}",
                       url=f"https://www.youtube.com/watch?v={vid}")
        elif data.startswith("t:"):
            a = fetch_anime(anime_id=int(data[2:]))
            trailer = a.get("trailer") or {}
            send_video(chat, f"🎬 تريلر {title_of(a)}",
                       url=f"https://www.youtube.com/watch?v={trailer.get('id')}")
        elif data.startswith("w:"):
            _, anime_id, idx = data.split(":")
            a = fetch_anime(anime_id=int(anime_id))
            label, template = SEARCHES[int(idx)]
            send_video(chat, f"🎬 {title_of(a)} - {label}",
                       query=template.format(title=title_of(a)))
        elif data.startswith("eps:"):
            _, anime_id, start = data.split(":")
            episodes(chat, int(anime_id), int(start))
        elif data.startswith("e:"):
            _, anime_id, ep = data.split(":")
            episode(chat, int(anime_id), int(ep))
        elif data.startswith("p:"):
            _, anime_id, ep = data.split(":")
            a = fetch_anime(anime_id=int(anime_id))
            send_video(chat, f"📺 {title_of(a)} - الحلقة {ep}",
                       query=f"{title_of(a)} episode {ep} official preview")
        elif data.startswith("s:"):
            song(chat, int(data[2:]))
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
