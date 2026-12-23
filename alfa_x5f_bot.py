# -*- coding: utf-8 -*-
# بوت ألفا - نسخة الاستضافة
# التوكن والمفتاح بيتحطوا في Render Environment Variables، مش في الكود
# TELEGRAM_TOKEN و OPENROUTER_KEY و DEVELOPER_ID

import os

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "PASTE_TELEGRAM_TOKEN_HERE")
OPENROUTER_KEY = os.environ.get("OPENROUTER_KEY", "PASTE_OPENROUTER_KEY_HERE")
BOT_USERNAME = "alfa_kareem1_bot"
DEVELOPER_ID = int(os.environ.get("DEVELOPER_ID", "0") or 0)
DAILY_LIMIT = 20

CHAT_MODELS = [
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
    "openrouter/free",
]
CODER_MODELS = [
    "recursive/flint-v1.1:free",
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-31b-it:free",
    "openrouter/free",
]

import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TELEGRAM_API = "https://api.telegram.org/bot" + TELEGRAM_TOKEN
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
BACKUP_TEXT_URL = "https://text.pollinations.ai/openai"

memory = {}
pending = {}
last_project = {}
last_image = {}
usage = {}
busy_users = set()
state_lock = threading.Lock()
developer_id = int(DEVELOPER_ID or 0)


def safe_print(text):
    try:
        print(str(text).encode("ascii", "replace").decode("ascii"), flush=True)
    except Exception:
        pass


def developer_file_path():
    try:
        folder = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        folder = os.getcwd()
    return os.path.join(folder, "alfa_developer_id.txt")


def load_developer_id():
    global developer_id
    if developer_id:
        return developer_id
    try:
        with open(developer_file_path(), "r", encoding="utf-8") as file:
            value = file.read().strip()
        if value.isdigit():
            developer_id = int(value)
    except Exception:
        pass
    return developer_id


def save_developer_id(user_id):
    global developer_id
    developer_id = int(user_id)
    try:
        with open(developer_file_path(), "w", encoding="utf-8") as file:
            file.write(str(developer_id))
        return True
    except Exception as error:
        safe_print("Could not save developer ID file: " + str(error))
        return False


def is_developer(user_id):
    return bool(developer_id) and int(user_id) == int(developer_id)


def check_limit(user_id):
    if is_developer(user_id):
        return True
    key = (int(user_id), time.strftime("%Y-%m-%d", time.gmtime()))
    with state_lock:
        count = usage.get(key, 0)
        if count >= DAILY_LIMIT:
            return False
        usage[key] = count + 1
        return True


def usage_left(user_id):
    if is_developer(user_id):
        return None
    key = (int(user_id), time.strftime("%Y-%m-%d", time.gmtime()))
    with state_lock:
        return max(0, DAILY_LIMIT - usage.get(key, 0))


def acquire_user(user_id):
    with state_lock:
        if user_id in busy_users:
            return False
        busy_users.add(user_id)
        return True


def release_user(user_id):
    with state_lock:
        busy_users.discard(user_id)


CHAT_SYSTEM = """You are ALFA, a friendly AI assistant and software developer.
Reply in Egyptian Arabic dialect by default. Only reply in another language if the user explicitly asks for it.
Be helpful, direct, and short. No filler, no repeated introductions.
You can help with chat, explanations, writing, ideas, study, and programming.
If the user wants a game, website, app, image, or logo, tell them to tap the buttons or use /game, /site, /app, /image, or /logo.
Do not claim live internet access. Never ask for a token, password, or secret key."""

GAME_SYSTEM = """You are a professional HTML5 game developer. Build the game immediately.
Return only one complete HTML file from <!DOCTYPE html> to </html>. No explanation. No markdown fences.
Put CSS and JavaScript in the same file. Use no external files, libraries, images, or fake links. Draw with Canvas, CSS, or SVG.
Write compact working code with few comments. Check IDs, functions, brackets, and listeners before answering.
The game must be playable: start screen, instructions, start button, score or progress, win or lose state, end screen, restart button.
Support touch and keyboard. Make it responsive. Use landscape when the game needs it. Keep control buttons few, large, and clear.
Use requestAnimationFrame and correct collisions. Add simple WebAudio sounds after first tap, with mute when suitable.
Increase difficulty gradually when suitable. For car games use a third-person chase camera behind the car unless asked otherwise.
For shooter games keep aiming clear and avoid gore. If the request is huge, build the best complete playable version.
Use Arabic in-game text and RTL by default, unless the user explicitly asks for English."""

SITE_SYSTEM = """You are a professional website designer and developer. Build the website immediately.
Return only one complete HTML file from <!DOCTYPE html> to </html>. No explanation. No markdown fences.
Put CSS and JavaScript in the same file. Use no external files, images, fake links, or fake phone numbers. Draw with CSS, SVG, gradients, and shapes.
If the user gives a real WhatsApp number or link, use it. If not, contact buttons go to the contact section or form.
Write compact working code with few comments. Check IDs, functions, brackets, and listeners before answering.
Use RTL and clear Arabic text by default, unless the user explicitly asks for English.
Make a modern responsive design. Include header, navigation, hero, and fitting sections such as services, features, prices, schedule, FAQ, and contact.
Every button and internal link must work. Forms validate input and show success inside the page. Use real content, not Lorem ipsum."""

APP_SYSTEM = """You are a professional web app developer. Build the app or tool immediately.
Return only one complete HTML file from <!DOCTYPE html> to </html>. No explanation. No markdown fences.
Put CSS and JavaScript in the same file. Use no external files, images, or fake links. Draw icons with SVG or CSS.
Write compact working code. Every main button, input, and calculation must work. Check IDs, functions, brackets, and listeners.
Make a modern responsive interface. Use RTL and clear Arabic text by default, unless the user explicitly asks for English.
Show clear error and success messages. Use localStorage when saved data is needed. Add starter examples when helpful."""

CODE_SYSTEM = """You are a professional programmer. Write the requested code immediately.
Use exactly this format:
FILE: file_name.ext
NOTE: one short line explaining the code and how to run it, in Egyptian Arabic
Then the complete code.
Choose a suitable language and extension. If the request is a game, website, or interface, make one complete HTML file.
The code must be complete and runnable. No missing parts. No placeholder comments. No markdown fences.
Keep code compact and clear. Check brackets, variables, and functions before answering."""

FIX_SYSTEM = """You are a professional programmer who fixes bugs.
Use exactly this format:
FILE: file_name.ext
NOTE: one or two short lines explaining the bug and fix, in Egyptian Arabic
Then the complete fixed code.
Return full fixed code, not only the changed part, unless the user asks for only the part.
No markdown fences. If the problem is unclear, choose the most practical fix and complete it.
Check brackets, variables, and functions before answering."""

IMAGE_PROMPT_SYSTEM = """You are an expert image prompt engineer.
Convert the user request into one detailed English prompt for an AI image generator.
Return only the final prompt. No quotes, no explanation, no bullet points.
Include subject, action, environment, style, lighting, colors, composition, and quality.
Keep it safe for all ages. No nudity, no sexual content, no gore, no watermark.
Avoid readable text unless explicitly requested. For a logo, describe a clean centered vector logo on a plain background, simple shapes, no mockup.
Do not invent a real person likeness."""

TASK_INFO = {
    "explain": ("Explain simply in Egyptian Arabic. If Egyptian Arabic dialect, use simple Egyptian Arabic. Start with the simple idea, explain step by step, give a real-life example, end with a short summary and one check question.", 0.6, "ابعت الموضوع."),
    "study": ("Help the user study in Egyptian Arabic. Give simple explanation, important exam points, solved examples when needed, practice questions without answers, then answers separately at the end.", 0.6, "ابعت المادة أو الدرس."),
    "write": ("Write the requested text in Egyptian Arabic and requested style. Add a suitable title when needed. Send the text itself, not an explanation about it.", 0.8, "ابعت عايز أكتب ايه."),
    "story": ("Write a complete short story in Egyptian Arabic, with title, strong opening, events, dialogue, and clear or surprising ending. Do not stop in the middle.", 0.9, "ابعت فكرة القصة."),
    "post": ("Write a ready social media post in Egyptian Arabic. Strong opening, short clear lines, call to action when suitable, and suitable hashtags. Give short and longer versions if both fit.", 0.8, "ابعت موضوع البوست."),
    "translate": ("Translate Arabic to English or English to Arabic unless another language is requested. Keep meaning and style. Send only the translation. For a word or short phrase, add pronunciation and meaning briefly.", 0.3, "ابعت النص."),
    "summary": ("Summarize in the same language as the text. Clear points, then a two-line conclusion. Keep important names, numbers, and dates. Do not add new information.", 0.4, "ابعت النص الطويل."),
    "ideas": ("Give 15 varied practical ideas in Egyptian Arabic, ordered from easiest or strongest. Each idea one or two lines, with who it fits or how to do it. Do not repeat ideas.", 0.9, "ابعت الموضوع."),
    "quiz": ("Make 10 multiple-choice questions in Egyptian Arabic. Each has 4 numbered choices. Difficulty increases gradually. Put answers separately at the very end with one short explanation each.", 0.7, "ابعت موضوع الأسئلة."),
    "plan": ("Make a clear doable plan in Egyptian Arabic. Split into steps or days, each with exact action and approximate time. Add continuation tips and progress measurement. Keep it realistic for a beginner.", 0.7, "ابعت هدفك والمدة."),
    "business": ("Analyze the business idea in Egyptian Arabic: idea, target customer, problem, advantages, earning ways, marketing, first steps, risks and reduction. Do not invent certain numbers. End with a first 7 days plan.", 0.7, "ابعت فكرة المشروع."),
    "email": ("Write a ready email in Egyptian Arabic unless another language is requested. Clear subject, greeting, organized short body, clear request at end. Put missing data in square brackets like [Name].", 0.6, "ابعت الإيميل عن ايه ولمين."),
    "names": ("Suggest 20 names in Egyptian Arabic for a brand, channel, game, academy, or project. Split Arabic and English names when suitable. Add meaning or reason briefly. Do not claim username or domain availability.", 0.9, "ابعت عايز أسماء لايه."),
    "prompt": ("Improve the user prompt. Send two ready-to-copy versions: Arabic version and English version. Add style, quality, composition, or execution details as needed. Focus on the prompt itself.", 0.7, "ابعت الفكرة أو البرومبت."),
}

PROJECT_INFO = {
    "game": ("game", GAME_SYSTEM, "alfa-game.html"),
    "site": ("website", SITE_SYSTEM, "alfa-website.html"),
    "app": ("app", APP_SYSTEM, "alfa-app.html"),
}

MODE_QUESTIONS = {
    "game": "ابعت وصف اللعبة.",
    "site": "ابعت وصف الموقع.",
    "app": "ابعت وصف التطبيق.",
    "image": "ابعت وصف الصورة.",
    "logo": "ابعت وصف اللوجو.",
    "code": "ابعت طلب الكود.",
    "fix": "ابعت الكود اللي فيه مشكلة.",
    "edit": "ابعت التعديل.",
}
for command_name, info in TASK_INFO.items():
    MODE_QUESTIONS[command_name] = info[2]

WELCOME_TEXT = "أهلاً، أنا ألفا. اختار أو ابعت طلبك."

HELP_TEXT = """/game لعبة
/site موقع
/app تطبيق
/image صورة
/logo لوجو
/code كود
/fix إصلاح كود
/edit تعديل آخر مشروع
/explain شرح
/write كتابة
/ideas أفكار
/reset مسح الذاكرة
/limit رسايلك"""

MAIN_KEYBOARD = {
    "keyboard": [
        [{"text": "لعبة"}, {"text": "موقع"}],
        [{"text": "صورة"}, {"text": "لوجو"}],
        [{"text": "تطبيق"}, {"text": "كود"}],
        [{"text": "شرح"}, {"text": "كتابة"}],
        [{"text": "أفكار"}, {"text": "إلغاء"}],
    ],
    "resize_keyboard": True,
    "is_persistent": True,
}

BUTTON_MODES = {
    "لعبة": "game", "موقع": "site", "صورة": "image", "لوجو": "logo",
    "تطبيق": "app", "كود": "code", "شرح": "explain", "كتابة": "write",
    "أفكار": "ideas",
}

COMMAND_ALIASES = {
    "games": "game", "website": "site", "web": "site", "img": "image",
    "pic": "image", "photo": "image", "draw": "image", "clear": "reset",
    "dev": "iamdev",
}

BOT_COMMANDS = [
    {"command": "start", "description": "بدء البوت"},
    {"command": "game", "description": "عمل لعبة"},
    {"command": "site", "description": "عمل موقع"},
    {"command": "app", "description": "عمل تطبيق"},
    {"command": "image", "description": "عمل صورة"},
    {"command": "logo", "description": "عمل لوجو"},
    {"command": "code", "description": "كتابة كود"},
    {"command": "fix", "description": "إصلاح كود"},
    {"command": "edit", "description": "تعديل آخر مشروع"},
    {"command": "explain", "description": "شرح أي موضوع"},
    {"command": "study", "description": "مذاكرة وحل أسئلة"},
    {"command": "write", "description": "كتابة مقال أو نص"},
    {"command": "story", "description": "كتابة قصة"},
    {"command": "post", "description": "كتابة بوست"},
    {"command": "translate", "description": "ترجمة نص"},
    {"command": "summary", "description": "تلخيص نص"},
    {"command": "ideas", "description": "أفكار جديدة"},
    {"command": "quiz", "description": "عمل اختبار"},
    {"command": "plan", "description": "عمل خطة"},
    {"command": "business", "description": "أفكار مشروع وتسويق"},
    {"command": "email", "description": "كتابة إيميل"},
    {"command": "names", "description": "اقتراح أسماء"},
    {"command": "prompt", "description": "تحسين برومبت"},
    {"command": "again", "description": "صورة تانية بنفس الوصف"},
    {"command": "help", "description": "كل الأوامر"},
    {"command": "reset", "description": "مسح ذاكرة الشات"},
    {"command": "cancel", "description": "إلغاء الطلب"},
    {"command": "limit", "description": "الرسايل الباقية"},
]

WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")
seen_updates = set()


def tg(method, data=None, timeout=40):
    request = urllib.request.Request(
        TELEGRAM_API + "/" + method,
        data=json.dumps(data or {}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="ignore")[:500]
        safe_print("Telegram error " + method + ": " + str(error.code) + " " + details)
        if error.code == 409:
            safe_print("Another copy of the bot may be running. Stop the old copy.")
        return {}
    except Exception as error:
        safe_print("Telegram error " + method + ": " + str(error))
        return {}


def split_text(text, limit=3900):
    chunks = []
    text = str(text).strip()
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < 1000:
            cut = limit
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks or ["Done."]


def send(chat_id, text, reply_markup=None):
    chunks = split_text(text or "Done.")
    ok = True
    for index, chunk in enumerate(chunks):
        data = {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True}
        if reply_markup and index == 0:
            data["reply_markup"] = reply_markup
        if not tg("sendMessage", data).get("ok"):
            ok = False
    return ok


def keep_action(chat_id, action):
    stop_event = threading.Event()
    def worker():
        while not stop_event.is_set():
            tg("sendChatAction", {"chat_id": chat_id, "action": action}, timeout=15)
            stop_event.wait(4)
    threading.Thread(target=worker, daemon=True).start()
    return stop_event


def send_file(chat_id, field, filename, data_bytes, content_type, caption=""):
    boundary = "----AlfaBot" + str(random.randint(100000000, 999999999))
    body = bytearray()
    def add_field(name, value):
        body.extend(("--" + boundary + "\r\n").encode("utf-8"))
        body.extend(('Content-Disposition: form-data; name="' + name + '"\r\n\r\n').encode("utf-8"))
        body.extend(str(value).encode("utf-8"))
        body.extend(b"\r\n")
    add_field("chat_id", chat_id)
    if caption:
        add_field("caption", caption[:1024])
    body.extend(("--" + boundary + "\r\n").encode("utf-8"))
    body.extend(('Content-Disposition: form-data; name="' + field + '"; filename="' + filename + '"\r\n').encode("utf-8"))
    body.extend(("Content-Type: " + content_type + "\r\n\r\n").encode("utf-8"))
    body.extend(data_bytes)
    body.extend(b"\r\n")
    body.extend(("--" + boundary + "--\r\n").encode("utf-8"))
    method = "sendDocument" if field == "document" else "sendPhoto"
    request = urllib.request.Request(
        TELEGRAM_API + "/" + method,
        data=bytes(body),
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
        if result.get("ok"):
            return True
        safe_print("Telegram file error: " + str(result)[:500])
        return False
    except Exception as error:
        safe_print("Telegram file error: " + str(error))
        return False


def content_type_for(filename):
    lower = filename.lower()
    if lower.endswith(".html"):
        return "text/html"
    if lower.endswith(".py"):
        return "text/x-python"
    if lower.endswith(".js"):
        return "text/javascript"
    if lower.endswith(".css"):
        return "text/css"
    if lower.endswith(".json"):
        return "application/json"
    if lower.endswith(".svg"):
        return "image/svg+xml"
    if lower.endswith(".md"):
        return "text/markdown"
    return "text/plain"


def send_document(chat_id, filename, content, caption=""):
    data_bytes = content.encode("utf-8") if isinstance(content, str) else content
    return send_file(chat_id, "document", filename, data_bytes, content_type_for(filename), caption)


def send_photo(chat_id, image_bytes, caption="", filename="alfa-image.jpg"):
    content_type = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
    return send_file(chat_id, "photo", filename, image_bytes, content_type, caption)


def normalize_content(content):
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(part.get("text") or part.get("content") or "")
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts).strip()
    return ""


def parse_ai_response(data):
    choices = data.get("choices") or []
    if not choices:
        return None
    message = choices[0].get("message") or {}
    return normalize_content(message.get("content")) or None


def openrouter_ai(messages, models, temperature, max_tokens, timeout):
    payload = {"models": models, "messages": messages, "temperature": temperature}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    request = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + OPENROUTER_KEY,
            "Content-Type": "application/json",
            "HTTP-Referer": "https://t.me/" + BOT_USERNAME,
            "X-Title": "ALFA Telegram Bot",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        answer = parse_ai_response(data)
        if not answer:
            safe_print("OpenRouter returned an empty answer.")
        return answer
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="ignore")[:500]
        safe_print("OpenRouter error: " + str(error.code) + " " + details)
        return None
    except Exception as error:
        safe_print("OpenRouter error: " + str(error))
        return None


def backup_ai(messages, temperature, timeout):
    for model in ("openai-fast", "openai"):
        payload = {"model": model, "messages": messages, "temperature": temperature}
        request = urllib.request.Request(
            BACKUP_TEXT_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 ALFA Telegram Bot"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8", errors="ignore")
            try:
                answer = parse_ai_response(json.loads(raw))
            except Exception:
                answer = raw.strip()
            if answer:
                return answer
        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="ignore")[:300]
            safe_print("Backup AI error: " + str(error.code) + " " + details)
            if error.code != 404:
                return None
        except Exception as error:
            safe_print("Backup AI error: " + str(error))
            return None
    return None


def ai(messages, models=None, temperature=0.7, max_tokens=None, timeout=60):
    answer = openrouter_ai(messages, models or CHAT_MODELS, temperature, max_tokens, timeout)
    if answer:
        return answer
    safe_print("Trying backup AI provider.")
    return backup_ai(messages, temperature, min(timeout, 60))


def ask_chat(key, user_text):
    with state_lock:
        history = memory.setdefault(key, [])
        history.append({"role": "user", "content": user_text})
        history = history[-10:]
        memory[key] = history
        messages = [{"role": "system", "content": CHAT_SYSTEM}] + list(history)
    answer = ai(messages, CHAT_MODELS, 0.7, 900, 45)
    with state_lock:
        history = memory.setdefault(key, [])
        if answer:
            history.append({"role": "assistant", "content": answer})
            memory[key] = history[-10:]
        elif history and history[-1].get("content") == user_text:
            history.pop()
    return answer or "الخدمة مشغولة، ابعت تاني بعد شوية."


def ask_task(system_prompt, user_text, temperature):
    system_prompt += " Reply in Egyptian Arabic unless the user explicitly asks for another language. Be direct, no filler."
    return ai(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_text}],
        CHAT_MODELS, temperature, 1800, 60,
    )


def extract_html(answer):
    if not answer:
        return None
    lower = answer.lower()
    start = lower.find("<!doctype html")
    if start == -1:
        start = lower.find("<html")
    if start == -1:
        return None
    end = lower.rfind("</html>")
    if end == -1 or end < start:
        return None
    return answer[start:end + len("</html>")].strip()


def make_html_project(chat_id, key, kind, request, old_html=None):
    label, system_prompt, filename = PROJECT_INFO[kind]
    if old_html:
        user_prompt = ("Current project:\n" + old_html + "\n\nEdit request:\n" + request +
                       "\n\nReturn the complete edited HTML file and keep the rest working.")
    else:
        user_prompt = request
    stop_event = keep_action(chat_id, "upload_document")
    try:
        answer = ai(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            CODER_MODELS, 0.35, 12000, 120,
        )
        html_code = extract_html(answer)
        if not html_code:
            retry = "Build a shorter complete working version. Return HTML only:\n" + request
            answer = ai(
                [{"role": "system", "content": system_prompt}, {"role": "user", "content": retry}],
                CODER_MODELS, 0.3, 9000, 90,
            )
            html_code = extract_html(answer)
    finally:
        stop_event.set()
    if not html_code:
        send(chat_id, "معرفتش أبني الملف، ابعت وصف أقصر.")
        return
    with state_lock:
        last_project[key] = {"kind": kind, "request": request, "html": html_code}
    caption = ""
    if not send_document(chat_id, filename, html_code, caption):
        send(chat_id, html_code)


def edit_last_project(chat_id, key, request):
    with state_lock:
        project = last_project.get(key)
    if not project:
        send(chat_id, "ابني لعبة أو موقع الأول.")
        return
    make_html_project(chat_id, key, project["kind"], request, old_html=project["html"])


def parse_code_answer(answer):
    if not answer:
        return None, "", ""
    lines = answer.strip().splitlines()
    filename = None
    note = ""
    index = 0
    if lines and lines[0].strip().upper().startswith("FILE:"):
        filename = re.sub(r"[^A-Za-z0-9_.-]", "_", lines[0].split(":", 1)[1].strip())
        index = 1
    if index < len(lines) and lines[index].strip().upper().startswith("NOTE:"):
        note = lines[index].split(":", 1)[1].strip()
        index += 1
    code = "\n".join(lines[index:]).strip()
    code = re.sub(r"^```[A-Za-z0-9_-]*\s*", "", code)
    code = re.sub(r"\s*```$", "", code)
    return filename, note, code.strip()


def make_code(chat_id, request, fix=False):
    stop_event = keep_action(chat_id, "upload_document")
    try:
        answer = ai(
            [{"role": "system", "content": FIX_SYSTEM if fix else CODE_SYSTEM},
             {"role": "user", "content": request}],
            CODER_MODELS, 0.3, 10000, 120,
        )
    finally:
        stop_event.set()
    if not answer:
        send(chat_id, "الخدمة مشغولة، ابعت تاني بعد شوية.")
        return
    filename, note, code = parse_code_answer(answer)
    html_code = extract_html(code or answer)
    if html_code:
        filename = filename or "alfa-project.html"
        if not filename.lower().endswith(".html"):
            filename += ".html"
        code = html_code
    if filename and code:
        caption = note
        if not send_document(chat_id, filename, code, caption):
            send(chat_id, (note + "\n\n" if note else "") + code)
    else:
        send(chat_id, answer)


def has_non_ascii(text):
    return any(ord(char) > 127 for char in text)


def download_image(english_prompt):
    attempts = [
        {"width": 1024, "height": 1024, "seed": random.randint(1, 999999), "nologo": "true", "model": "flux"},
        {"width": 1024, "height": 1024, "seed": random.randint(1, 999999)},
    ]
    encoded = urllib.parse.quote(english_prompt[:800], safe="")
    for params in attempts:
        url = "https://image.pollinations.ai/prompt/" + encoded + "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ALFA Telegram Bot"})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                image_bytes = response.read()
                content_type = response.headers.get_content_type()
            is_jpeg = image_bytes.startswith(b"\xff\xd8")
            is_png = image_bytes.startswith(b"\x89PNG")
            is_webp = image_bytes.startswith(b"RIFF") and b"WEBP" in image_bytes[:16]
            if len(image_bytes) > 5000 and (content_type.startswith("image/") or is_jpeg or is_png or is_webp):
                return image_bytes, ("png" if is_png else "jpg")
            safe_print("Image download invalid: " + str(content_type) + ", " + str(len(image_bytes)) + " bytes")
        except Exception as error:
            safe_print("Image generation error: " + str(error))
            time.sleep(3)
    return None, "jpg"


def make_image(chat_id, key, request, logo=False):
    prompt_request = ("Logo design request: " + request) if logo else request
    stop_event = keep_action(chat_id, "upload_photo")
    try:
        if logo or has_non_ascii(request):
            english_prompt = ai(
                [{"role": "system", "content": IMAGE_PROMPT_SYSTEM},
                 {"role": "user", "content": prompt_request}],
                CHAT_MODELS, 0.7, 220, 35,
            )
            if not english_prompt or len(english_prompt) > 1000:
                english_prompt = prompt_request
        else:
            english_prompt = prompt_request + ", detailed, high quality"
        english_prompt = " ".join(english_prompt.replace('"', "").split())
        image_bytes, extension = download_image(english_prompt)
    finally:
        stop_event.set()
    if not image_bytes:
        send(chat_id, "معرفتش أعمل الصورة، جرب تاني بعد شوية.")
        return
    with state_lock:
        last_image[key] = {"request": request, "logo": logo}
    filename = "alfa-" + ("logo" if logo else "image") + "." + extension
    caption = ""
    sent = send_photo(chat_id, image_bytes, caption, filename)
    if logo and sent:
        send_document(chat_id, filename, image_bytes, "")
    if not sent:
        send_document(chat_id, filename, image_bytes, caption)


def make_image_again(chat_id, key):
    with state_lock:
        info = last_image.get(key)
    if not info:
        send(chat_id, "اعمل صورة الأول.")
        return
    make_image(chat_id, key, info["request"], logo=info["logo"])


def parse_command(text):
    if not text.startswith("/"):
        return None, ""
    parts = text.split(maxsplit=1)
    first = parts[0][1:]
    rest = parts[1].strip() if len(parts) > 1 else ""
    if "@" in first:
        command, username = first.split("@", 1)
        if username.lower() != BOT_USERNAME.lower():
            return "ignore", ""
    else:
        command = first
    return COMMAND_ALIASES.get(command.lower(), command.lower()), rest


def detect_mode(text):
    clean = text.strip().lower()
    if clean.startswith(("ازاي", "إزاي", "كيف", "ليه", "ايه", "إيه")):
        return None
    arabic_verbs = ("اعمل", "اصنع", "صمم", "عايز", "ارسم", "ابني", "اكتب")
    if any(verb in clean for verb in arabic_verbs):
        if "لوجو" in clean or "شعار" in clean:
            return "logo"
        if "صورة" in clean:
            return "image"
        if "لعبة" in clean:
            return "game"
        if "موقع" in clean:
            return "site"
        if "تطبيق" in clean:
            return "app"
        if "كود" in clean:
            return "code"
    if clean.startswith(("how ", "why ", "what ", "explain ")):
        return None
    patterns = [
        ("logo", r"\b(make|create|design|build|want)\b.{0,25}\blogo\b"),
        ("image", r"\b(draw|make|create|generate|want)\b.{0,25}\b(image|picture|photo)\b"),
        ("game", r"\b(make|create|design|build|want)\b.{0,25}\bgame\b"),
        ("site", r"\b(make|create|design|build|want)\b.{0,25}\b(website|site|landing page)\b"),
        ("app", r"\b(make|create|design|build|want)\b.{0,25}\b(app|tool|calculator)\b"),
        ("code", r"\b(write|make|create)\b.{0,25}\b(code|program|script)\b"),
    ]
    for mode, pattern in patterns:
        if re.search(pattern, clean):
            return mode
    return None


def execute_mode(chat_id, key, mode, request):
    if mode in PROJECT_INFO:
        make_html_project(chat_id, key, mode, request)
    elif mode == "edit":
        edit_last_project(chat_id, key, request)
    elif mode == "image":
        make_image(chat_id, key, request, logo=False)
    elif mode == "logo":
        make_image(chat_id, key, request, logo=True)
    elif mode == "again":
        make_image_again(chat_id, key)
    elif mode == "code":
        make_code(chat_id, request, fix=False)
    elif mode == "fix":
        make_code(chat_id, request, fix=True)
    elif mode in TASK_INFO:
        system_prompt, temperature, _question = TASK_INFO[mode]
        stop_event = keep_action(chat_id, "typing")
        try:
            answer = ask_task(system_prompt, request, temperature)
        finally:
            stop_event.set()
        send(chat_id, answer or "الخدمة مشغولة، ابعت تاني بعد شوية.")
    else:
        stop_event = keep_action(chat_id, "typing")
        try:
            answer = ask_chat(key, request)
        finally:
            stop_event.set()
        send(chat_id, answer)


def run_mode(chat_id, user_id, key, mode, request):
    if not acquire_user(user_id):
        send(chat_id, "استنى أخلص اللي قبله.")
        return
    try:
        if not check_limit(user_id):
            send(chat_id, "خلصت رسايل النهاردة.")
            return
        execute_mode(chat_id, key, mode, request)
    finally:
        release_user(user_id)


def handle_message(message):
    chat = message.get("chat") or {}
    sender = message.get("from") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type", "private")
    user_id = sender.get("id") or chat_id
    text = (message.get("text") or message.get("caption") or "").strip()
    if not chat_id or not user_id:
        return
    key = (chat_id, user_id)

    if not text:
        if chat_type == "private":
            send(chat_id, "ابعت رسالة مكتوبة.", MAIN_KEYBOARD)
        return

    if chat_type in ("group", "supergroup"):
        mention = "@" + BOT_USERNAME
        if not text.startswith("/") and mention.lower() not in text.lower():
            return
        text = re.sub(re.escape(mention), "", text, flags=re.IGNORECASE).strip()
        if not text:
            send(chat_id, "أنا هنا، ابعت طلبك.")
            return

    if text == "إلغاء":
        with state_lock:
            pending.pop(key, None)
        send(chat_id, "اتلغى.", MAIN_KEYBOARD)
        return

    if text in BUTTON_MODES:
        mode = BUTTON_MODES[text]
        with state_lock:
            pending[key] = mode
        send(chat_id, MODE_QUESTIONS[mode])
        return

    command, rest = parse_command(text)
    if command == "ignore":
        return

    if command:
        if command == "start":
            with state_lock:
                pending.pop(key, None)
            send(chat_id, WELCOME_TEXT, MAIN_KEYBOARD)
            return
        if command == "help":
            send(chat_id, HELP_TEXT, MAIN_KEYBOARD)
            return
        if command == "reset":
            with state_lock:
                memory.pop(key, None)
                pending.pop(key, None)
            send(chat_id, "اتمسحت الذاكرة.", MAIN_KEYBOARD)
            return
        if command == "cancel":
            with state_lock:
                pending.pop(key, None)
            send(chat_id, "اتلغى.", MAIN_KEYBOARD)
            return
        if command == "myid":
            status = "المطور: رسايل غير محدودة." if is_developer(user_id) else "مستخدم عادي."
            send(chat_id, "رقمك: " + str(user_id) + "\n" + status)
            return
        if command == "iamdev":
            if chat_type != "private":
                send(chat_id, "ابعت /iamdev في الخاص.")
            elif is_developer(user_id):
                send(chat_id, "انت المطور أصلاً، رسايلك غير محدودة.")
            elif developer_id:
                send(chat_id, "المطور متسجل بحساب تاني.")
            else:
                saved = save_developer_id(user_id)
                if saved:
                    send(chat_id, "بقيت المطور، رسايلك غير محدودة. رقمك: " + str(user_id))
                else:
                    send(chat_id, "بقيت المطور في التشغيل ده. حط الرقم ده في DEVELOPER_ID عشان يثبت: " + str(user_id))
            return
        if command == "limit":
            if is_developer(user_id):
                send(chat_id, "المطور: رسايل غير محدودة.")
            else:
                send(chat_id, "باقيلك النهاردة: " + str(usage_left(user_id)))
            return
        if command == "again":
            run_mode(chat_id, user_id, key, "again", "")
            return
        if command in MODE_QUESTIONS:
            if rest:
                run_mode(chat_id, user_id, key, command, rest)
            else:
                with state_lock:
                    pending[key] = command
                send(chat_id, MODE_QUESTIONS[command])
            return
        send(chat_id, "أمر غير معروف، ابعت /help")
        return

    with state_lock:
        mode = pending.pop(key, None)
    if mode:
        run_mode(chat_id, user_id, key, mode, text)
        return
    mode = detect_mode(text)
    run_mode(chat_id, user_id, key, mode or "chat", text)


def safe_handle(message):
    try:
        handle_message(message)
    except Exception as error:
        safe_print("Handle message error: " + str(error))
        chat_id = (message.get("chat") or {}).get("id")
        if chat_id:
            send(chat_id, "حصلت مشكلة، جرب تاني.")


def set_bot_commands():
    tg("setMyCommands", {"commands": BOT_COMMANDS}, timeout=20)


def run_webhook_server(external_url, port):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class WebhookHandler(BaseHTTPRequestHandler):
        def reply(self, code, text):
            body = text.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/health"):
                self.reply(200, "ALFA bot is running")
            else:
                self.reply(404, "Not found")

        def do_POST(self):
            if self.path != "/webhook":
                self.reply(404, "Not found")
                return
            if WEBHOOK_SECRET and self.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
                self.reply(403, "Forbidden")
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                update = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception:
                self.reply(400, "Bad request")
                return
            self.reply(200, "OK")
            update_id = update.get("update_id")
            with state_lock:
                if update_id in seen_updates:
                    return
                seen_updates.add(update_id)
                if len(seen_updates) > 1000:
                    seen_updates.clear()
                    seen_updates.add(update_id)
            message = update.get("message")
            if message:
                threading.Thread(target=safe_handle, args=(message,), daemon=True).start()

        def log_message(self, format, *args):
            pass

    webhook_url = external_url.rstrip("/") + "/webhook"
    data = {
        "url": webhook_url,
        "allowed_updates": ["message"],
        "drop_pending_updates": True,
        "max_connections": 10,
    }
    if WEBHOOK_SECRET:
        data["secret_token"] = WEBHOOK_SECRET
    result = tg("setWebhook", data, timeout=20)
    if not result.get("ok"):
        safe_print("Webhook setup failed: " + str(result)[:300])
    safe_print("ALFA bot is running on hosting.")
    if not developer_id:
        safe_print("Send /iamdev to the bot once.")
    ThreadingHTTPServer(("0.0.0.0", port), WebhookHandler).serve_forever()


def main():
    if "PASTE_" in TELEGRAM_TOKEN or ":" not in TELEGRAM_TOKEN:
        safe_print("Paste your real Telegram token in TELEGRAM_TOKEN first.")
        return
    if "PASTE_" in OPENROUTER_KEY or not OPENROUTER_KEY.startswith("sk-or-"):
        safe_print("Paste your real OpenRouter key in OPENROUTER_KEY first.")
        return
    load_developer_id()
    me = tg("getMe", {}, timeout=20)
    if not me.get("ok"):
        safe_print("Bot token check failed. Check TELEGRAM_TOKEN and internet connection.")
        return
    set_bot_commands()
    external_url = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("PUBLIC_URL")
    port = int(os.environ.get("PORT", "0") or 0)
    if external_url and port:
        run_webhook_server(external_url, port)
        return
    tg("deleteWebhook", {"drop_pending_updates": True}, timeout=20)
    offset = 0
    last = tg("getUpdates", {"offset": -1, "timeout": 0, "allowed_updates": ["message"]}, timeout=20)
    if last.get("ok") and last.get("result"):
        offset = int(last["result"][-1]["update_id"]) + 1
    safe_print("ALFA bot is running.")
    if not developer_id:
        safe_print("Send /iamdev to the bot once.")
    while True:
        result = tg("getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message"]}, timeout=40)
        if not result.get("ok"):
            time.sleep(3)
            continue
        for update in result.get("result", []):
            offset = int(update["update_id"]) + 1
            message = update.get("message")
            if message:
                threading.Thread(target=safe_handle, args=(message,), daemon=True).start()
        time.sleep(0.2)


if __name__ == "__main__":
    main()
