import os, re, json, time, base64, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

TG = os.environ.get("TELEGRAM_TOKEN", "")
OR_KEY = os.environ.get("OPENROUTER_KEY", "")
GH = os.environ.get("GITHUB_TOKEN", "")
OWNER = "keramehab012-create"
REPO = "kareem-bot-"
BASE = "https://kareem-bot.vercel.app"
LIMIT = 20
MODELS_CODE = ["recursive/flint-v1.1:free", "google/gemma-4-31b-it:free", "nvidia/nemotron-3.5-lightning:free", "openrouter/free"]
MODELS_TEXT = ["google/gemma-4-26b-a4b-it:free", "nvidia/nemotron-3.5-lightning:free", "openrouter/free"]
WORKFLOW_PATH = ".github/workflows/build-apk.yml"
WORKFLOW = """name: Build APK
on:
  repository_dispatch:
    types: [build-apk]
permissions:
  contents: write
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Create app
        env:
          HTML_PATH: ${{ github.event.client_payload.html_path }}
          APP_NAME: ${{ github.event.client_payload.app_name }}
          ORIENTATION: ${{ github.event.client_payload.orientation }}
        run: |
          mkdir -p app/src/main/java/com/alfa/app app/src/main/assets app/src/main/res/values
          cp "$HTML_PATH" app/src/main/assets/index.html
          cat > settings.gradle <<'EOF'
          rootProject.name = 'AlfaApp'
          include ':app'
          EOF
          cat > build.gradle <<'EOF'
          buildscript { repositories { google(); mavenCentral() } dependencies { classpath 'com.android.tools.build:gradle:8.5.2' } }
          allprojects { repositories { google(); mavenCentral() } }
          EOF
          cat > app/build.gradle <<'EOF'
          apply plugin: 'com.android.application'
          android {
              namespace 'com.alfa.app'
              compileSdk 34
              defaultConfig { applicationId 'com.alfa.app'; minSdk 24; targetSdk 34; versionCode 1; versionName '1.0' }
          }
          EOF
          cat > app/src/main/res/values/strings.xml <<EOF
          <resources><string name="app_name">$APP_NAME</string></resources>
          EOF
          cat > app/src/main/AndroidManifest.xml <<EOF
          <?xml version="1.0" encoding="utf-8"?>
          <manifest xmlns:android="http://schemas.android.com/apk/res/android">
              <uses-permission android:name="android.permission.INTERNET" />
              <application android:label="@string/app_name" android:theme="@android:style/Theme.NoTitleBar.Fullscreen" android:usesCleartextTraffic="true">
                  <activity android:name=".MainActivity" android:exported="true" android:screenOrientation="$ORIENTATION" android:configChanges="orientation|screenSize|keyboardHidden">
                      <intent-filter>
                          <action android:name="android.intent.action.MAIN" />
                          <category android:name="android.intent.category.LAUNCHER" />
                      </intent-filter>
                  </activity>
              </application>
          </manifest>
          EOF
          cat > app/src/main/java/com/alfa/app/MainActivity.java <<'EOF'
          package com.alfa.app;
          import android.app.Activity;
          import android.os.Bundle;
          import android.webkit.WebSettings;
          import android.webkit.WebView;
          import android.webkit.WebViewClient;
          public class MainActivity extends Activity {
              private WebView web;
              protected void onCreate(Bundle b) {
                  super.onCreate(b);
                  web = new WebView(this);
                  setContentView(web);
                  WebSettings s = web.getSettings();
                  s.setJavaScriptEnabled(true);
                  s.setDomStorageEnabled(true);
                  s.setAllowFileAccess(true);
                  s.setMediaPlaybackRequiresUserGesture(false);
                  web.setWebViewClient(new WebViewClient());
                  web.loadUrl("file:///android_asset/index.html");
              }
              public void onBackPressed() {
                  if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed();
              }
          }
          EOF
      - name: Build
        run: |
          gradle wrapper --gradle-version 8.7
          ./gradlew assembleDebug --no-daemon
      - name: Save APK
        env:
          OUT_ID: ${{ github.event.client_payload.out_id }}
        run: |
          mkdir -p apks
          cp app/build/outputs/apk/debug/app-debug.apk "apks/$OUT_ID.apk"
          git config user.name "ALFA"
          git config user.email "alfa@users.noreply.github.com"
          git add "apks/$OUT_ID.apk"
          git commit -m "APK $OUT_ID" || exit 0
          git push
"""
DEVS = None
USAGE = {}
LAST = {}

def http_json(url, data=None, headers=None, method=None, timeout=55):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method=method or ("POST" if body else "GET"))
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "ignore")
            return r.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": raw[:300]}

def tg(method, **kw):
    return http_json("https://api.telegram.org/bot" + TG + "/" + method, kw, timeout=20)

def send(chat, text, buttons=None, force=False):
    kw = {"chat_id": chat, "text": text}
    if buttons:
        kw["reply_markup"] = {"inline_keyboard": buttons}
    if force:
        kw["reply_markup"] = {"force_reply": True, "input_field_placeholder": "اكتب هنا"}
    st, res = tg("sendMessage", **kw)
    try:
        return res["result"]["message_id"]
    except Exception:
        return None

def edit(chat, mid, text):
    if mid:
        tg("editMessageText", chat_id=chat, message_id=mid, text=text)

def gh(method, path, data=None):
    return http_json("https://api.github.com" + path, data, {
        "Authorization": "Bearer " + GH,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ALFA-Bot"}, method=method, timeout=30)

def get_file(path):
    st, res = gh("GET", "/repos/%s/%s/contents/%s" % (OWNER, REPO, path))
    if st == 200 and isinstance(res, dict) and res.get("content"):
        return base64.b64decode(res["content"]).decode("utf-8", "ignore"), res.get("sha")
    return None, None

def put_file(path, content, msg):
    _, sha = get_file(path)
    data = {"message": msg, "content": base64.b64encode(content.encode()).decode()}
    if sha:
        data["sha"] = sha
    st, res = gh("PUT", "/repos/%s/%s/contents/%s" % (OWNER, REPO, path), data)
    return st in (200, 201), res

def load_devs():
    global DEVS
    if DEVS is None:
        txt, _ = get_file("data/devs.json")
        try:
            DEVS = json.loads(txt) if txt else []
        except Exception:
            DEVS = []
    return DEVS

def is_dev(uid):
    return uid in load_devs()

def ai(system, user, code=False):
    models = MODELS_CODE if code else MODELS_TEXT
    last = ""
    for m in models:
        st, res = http_json("https://openrouter.ai/api/v1/chat/completions", {
            "model": m,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "max_tokens": 7000 if code else 1500,
            "temperature": 0.7},
            {"Authorization": "Bearer " + OR_KEY}, timeout=55)
        try:
            txt = res["choices"][0]["message"]["content"].strip()
            if txt:
                return txt
        except Exception:
            last = str(res)[:200]
    raise RuntimeError(last or "الذكاء الاصطناعي مش بيرد دلوقتي")

STAGES = ["فهم الطلب", "كتابة الكود", "مراجعة الكود", "رفع الملف", "تجهيز اللينك", "بدء بناء الـ APK"]

def bar(done, total):
    return "■" * done + "□" * (total - done)

def progress(chat, mid, title, stage, step):
    edit(chat, mid, "%s\nالمراحل: %s %d/6 | الباقي %d\nالخطوات: %s %d/12 | الباقي %d\nالآن: %s"
         % (title, bar(stage, 6), stage, 6 - stage, bar(step, 12), step, 12 - step, STAGES[stage - 1]))

def clean_html(txt):
    txt = re.sub(r"^```(?:html)?\s*", "", txt.strip())
    txt = re.sub(r"\s*```$", "", txt)
    i = txt.lower().find("<!doctype")
    if i < 0:
        i = txt.lower().find("<html")
    if i > 0:
        txt = txt[i:]
    return txt

def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:30] or "alfa") + "-" + str(int(time.time()))[-6:]

def create(chat, kind, request):
    names = {"game": "🎮 جاري تجهيز اللعبة", "site": "🌐 جاري تجهيز الموقع",
             "app": "📱 جاري تجهيز التطبيق", "image": "🖼 جاري تجهيز الصورة"}
    title = names[kind]
    mid = send(chat, title + "\nالمراحل: ■□□□□□ 1/6 | الباقي 5\nالخطوات: ■■□□□□□□□□□□ 2/12 | الباقي 10\nالآن: فهم الطلب")
    try:
        progress(chat, mid, title, 2, 4)
        if kind == "image":
            system = "أنت مصمم محترف. اعمل صورة SVG واحدة كاملة بالظبط زي الطلب، ألوان احترافية، من غير شرح. رجّع كود SVG بس."
            out = ai(system, request, code=True)
            out = re.sub(r"^```(?:svg|xml)?\s*", "", out.strip())
            out = re.sub(r"\s*```$", "", out)
            path = "images/%s.svg" % slug(request)
        else:
            system = ("أنت مطور محترف. اعمل ملف HTML واحد كامل وشغال 100% بالظبط زي طلب المستخدم، "
                      "من غير أي شرح ومن غير علامات كود. CSS وJavaScript جوه نفس الملف، من غير ملفات خارجية. "
                      "تصميم احترافي، عربي RTL لو الطلب عربي، يشتغل على الموبايل باللمس. "
                      "لو لعبة: تفتح أفقي على طول، تحكم لمس بسيط وواضح، صوت ونقاط ونهاية وبداية من جديد. "
                      "مفيش أجزاء ناقصة ولا كلام تجريبي.")
            out = clean_html(ai(system, request, code=True))
            folder = {"game": "games", "site": "sites", "app": "apps"}[kind]
            path = "%s/%s.html" % (folder, slug(request))
        progress(chat, mid, title, 3, 7)
        if len(out) < 200:
            raise RuntimeError("الكود طلع ناقص، جرّب تاني")
        progress(chat, mid, title, 4, 9)
        ok, res = put_file(path, out, "ALFA " + path)
        if not ok:
            raise RuntimeError("الرفع فشل: " + str(res)[:180])
        progress(chat, mid, title, 5, 11)
        link = "https://rawcdn.githack.com/%s/%s/main/%s" % (OWNER, REPO, path)
        lines = ["✅ جاهز", "🔗 اللينك:\n" + link]
        if kind in ("game", "app"):
            progress(chat, mid, title, 6, 12)
            out_id = path.split("/")[-1].rsplit(".", 1)[0]
            app_name = re.sub(r"[<>&\"']", "", request)[:24].strip() or "ALFA"
            st, res = gh("POST", "/repos/%s/%s/dispatches" % (OWNER, REPO), {
                "event_type": "build-apk",
                "client_payload": {"html_path": path, "out_id": out_id, "app_name": app_name,
                                   "orientation": "sensorLandscape" if kind == "game" else "portrait"}})
            apk = "https://raw.githubusercontent.com/%s/%s/main/apks/%s.apk" % (OWNER, REPO, out_id)
            if st == 204:
                lines.append("📱 الـ APK:\n" + apk + "\nيجهز بعد 3-5 دقائق، لو ما فتحش استنى وافتحه تاني")
            else:
                lines.append("📱 الـ APK ما بدأش: " + str(res)[:150])
        edit(chat, mid, "\n".join(lines))
    except Exception as e:
        edit(chat, mid, "حصلت مشكلة: " + str(e)[:250] + "\nجرّب تاني")

def answer(chat, request, mode=""):
    system = "أنت ALFA، مساعد ذكي. رد بالعربي البسيط، مختصر ومفيد، من غير كلام زيادة."
    if mode:
        system += " المطلوب: " + mode
    try:
        send(chat, ai(system, request)[:3900])
    except Exception as e:
        send(chat, "حصلت مشكلة: " + str(e)[:200])

PROMPTS = {"game": "اكتب وصف اللعبة اللي عايزها", "site": "اكتب وصف الموقع اللي عايزه",
           "app": "اكتب وصف التطبيق اللي عايزه", "image": "اكتب وصف الصورة أو اللوجو اللي عايزه"}
MODES = {"code": "اكتب كود كامل شغال مع شرح بسيط", "fix": "صلّح المشكلة واشرح السبب ببساطة",
         "edit": "عدّل النص أو الكود اللي هيتبعت", "study": "اشرح للمذاكرة ببساطة مع أمثلة",
         "write": "اكتب نص احترافي", "story": "اكتب قصة مشوقة", "translate": "ترجم بدقة",
         "summary": "لخّص في نقاط قصيرة", "quiz": "اعمل أسئلة اختيار من متعدد مع الإجابات في الآخر",
         "plan": "اعمل خطة عملية بخطوات", "business": "أفكار بيزنس عملية",
         "email": "اكتب إيميل احترافي", "names": "اقترح أسماء حلوة",
         "prompt": "اكتب برومبت احترافي جاهز للنسخ"}

def kind_of(text):
    t = text.lower()
    if any(w in t for w in ["لعبة", "لعبه", "جيم", "game"]):
        return "game"
    if any(w in t for w in ["تطبيق", "ابلكيشن", "أبلكيشن", "app"]):
        return "app"
    if any(w in t for w in ["موقع", "صفحة ويب", "site", "website"]):
        return "site"
    if any(w in t for w in ["صورة", "صوره", "لوجو", "شعار", "image", "logo"]):
        return "image"
    return None

def handle(msg):
    chat = msg["chat"]["id"]
    uid = msg["from"]["id"]
    text = (msg.get("text") or "").strip()
    if not text:
        return
    if text.startswith("/iamdev"):
        devs = load_devs()
        if devs and uid not in devs:
            send(chat, "الأمر ده للمطور بس")
            return
        if uid not in devs:
            devs.append(uid)
            put_file("data/devs.json", json.dumps(devs), "dev")
        send(chat, "تمام، أنت المطور. رسايلك بدون حد ✅")
        return
    if not is_dev(uid):
        key = time.strftime("%Y-%m-%d") + ":" + str(uid)
        USAGE[key] = USAGE.get(key, 0) + 1
        if USAGE[key] > LIMIT:
            send(chat, "خلصت %d رسالة النهاردة، جرّب بكرة" % LIMIT)
            return
    if text.startswith("/start") or text.startswith("/help"):
        send(chat, "أهلاً بيك في ALFA 👋\nاختار أو اكتب طلبك على طول:", buttons=[
            [{"text": "🎮 لعبة", "callback_data": "game"}, {"text": "🌐 موقع", "callback_data": "site"}],
            [{"text": "📱 تطبيق", "callback_data": "app"}, {"text": "🖼 صورة / لوجو", "callback_data": "image"}]])
        return
    if text.startswith("/limit"):
        send(chat, "أنت المطور، بدون حد ✅" if is_dev(uid) else "الحد %d رسالة في اليوم" % LIMIT)
        return
    if text.startswith("/reset") or text.startswith("/cancel"):
        LAST.pop(uid, None)
        send(chat, "تمام، اتلغى ✅")
        return
    if text.startswith("/again"):
        last = LAST.get(uid)
        if last:
            create(chat, last[0], last[1])
        else:
            send(chat, "مفيش طلب قبل كده")
        return
    reply = (msg.get("reply_to_message") or {}).get("text", "")
    for k, p in PROMPTS.items():
        if reply == p:
            LAST[uid] = (k, text)
            create(chat, k, text)
            return
    if reply == "ابعت طلبك هنا":
        answer(chat, text)
        return
    m = re.match(r"^/(\w+)(?:@\w+)?\s*(.*)$", text, re.S)
    if m and m.group(1) in list(PROMPTS) + list(MODES):
        cmd, arg = m.group(1), m.group(2).strip()
        if cmd in PROMPTS:
            if arg:
                LAST[uid] = (cmd, arg)
                create(chat, cmd, arg)
            else:
                send(chat, PROMPTS[cmd], force=True)
        else:
            if arg:
                answer(chat, arg, MODES[cmd])
            else:
                send(chat, "ابعت طلبك هنا", force=True)
        return
    kind = kind_of(text)
    if kind and any(w in text for w in ["اعمل", "اصنع", "صمم", "ابني", "عايز", "make", "create"]):
        LAST[uid] = (kind, text)
        create(chat, kind, text)
        return
    answer(chat, text)

def handle_callback(cb):
    chat = cb["message"]["chat"]["id"]
    data = cb.get("data", "")
    tg("answerCallbackQuery", callback_query_id=cb["id"])
    if data in PROMPTS:
        send(chat, PROMPTS[data], force=True)

def setup():
    tg("setWebhook", url=BASE + "/api/alfa4")
    txt, _ = get_file(WORKFLOW_PATH)
    if txt:
        return "ربط البوت: تمام\nملف بناء الـ APK: موجود وجاهز"
    ok, res = put_file(WORKFLOW_PATH, WORKFLOW, "ALFA APK workflow")
    if ok:
        return "ربط البوت: تمام\nملف بناء الـ APK: اتعمل"
    return "ربط البوت: تمام\nملف بناء الـ APK: فشل\n" + str(res)[:300]

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        body = setup() if q.get("setup") else "ALFA شغال ✅"
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            upd = json.loads(self.rfile.read(n) or b"{}")
            if "message" in upd:
                handle(upd["message"])
            elif "callback_query" in upd:
                handle_callback(upd["callback_query"])
        except Exception:
            pass
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass
