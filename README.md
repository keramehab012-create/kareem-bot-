# kareem-bot- — بوتات تيليجرام (ألفا + أنيمي)

بوتات تيليجرام شغالة كـ Python serverless functions على Vercel، وكل واحدة ليها ويبهوك.

**الدومين:** https://kareem-bot.vercel.app (صفحة بسيطة على الروت، والـ API كله تحت `/api/...`)

## الـ Endpoints

| المسار | الوظيفة |
| --- | --- |
| `/api/bot` | بوت ألفا: محادثة عربية، صور، وأوامر `/start` `/help` `/reset` `/limit` `/iamdev` |
| `/api/webhook` | نسخة الويبهوك من ألفا (موديلات مجانية من OpenRouter) |
| `/api/alfa` | نسخة ألفا اللي بترفع صفحات الويب على الريبو |
| `/api/alfa4` | نسخة ألفا + بناء APK (بتبعت `repository_dispatch` للـ workflow) |
| `/api/anime` | بوت الأنمي: بيانات من Jikan API |

ربط أي بوت بالويبهوك: افتح `/api/<name>?setup=1` في المتصفح.

## متغيرات البيئة

`TELEGRAM_TOKEN`, `OPENROUTER_KEY`, `DEV_ID` (أو `DEVELOPER_ID`), `ANIME_TOKEN`, `BASE_URL`, `GITHUB_TOKEN` (للرفع وبناء الـ APK).

كل التوكنات في Environment Variables على Vercel — مفيش ولا واحد في الكود.

## الهيكل

- `api/` — الـ serverless functions
- `apps/` — صفحات ويب ولّدها البوت ورفعها على الريبو
- `games/` — ألعاب XO ولّدها البوت
- `alfa_x5f_bot.py`, `anime.py` — نسخ standalone بتشغل سيرفر HTTP لوحدها (مناسبة لـ Render)
- `.github/workflows/build-apk.yml` — بيبني APK من صفحة HTML عبر `repository_dispatch` ويحفظه في `apks/`
- `data/devs.json` — أرقام المطوّرين

الصفحات الجديدة اللي البوت بيرفعها بتتحفظ في `sites/` (الشغل القديم في `apps/` و `games/`).

## ملاحظات

- `whatsapp-bot/` بوت واتساب منفصل (Baileys) اترفع هنا بالغلط بمسار متداخل — مكانه ريبو لوحده.
- `api/alfa-menu-bot` سكربت بايثون من غير امتداد `.py`، يعني Vercel مش بيشغله. النسخة الشغالة في ريبو `alfa-menu-bot`.
