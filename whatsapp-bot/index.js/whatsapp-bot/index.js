const http = require('http');
const pino = require('pino');
const {
  default: makeWASocket,
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion
} = require('@whiskeysockets/【entity-baileys¦canonical_name=Baileys】');

let PREFIX = process.env.PREFIX || '.';
let enabled = true;
let pairingRequested = false;
const PHONE = (process.env.PHONE_NUMBER || '').replace(/\D/g, '');
const startedAt = Date.now();
const quizState = new Map();
const guessState = new Map();

http.createServer((req, res) => {
  res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('WhatsApp bot is running');
}).listen(process.env.PORT || 3000);

const jokes = [
  'مرة واحد راح للدكتور قاله كل ما اشرب شاي عيني توجعني، قاله شيل المعلقة من الكوباية.',
  'مرة نملة اتجوزت فيل، وبعد شهر طلبت الطلاق عشان بيخنقها وهو نايم.',
  'واحد بخيل وقع منه جنيه، فضل يدور عليه لحد ما لقاه جنيهين فزعل عشان خسر جنيه.'
];
const wisdom = [
  'اللي يصبر على تعب النهارده، يرتاح بكره.',
  'متقارنش بدايتك بوصول غيرك.',
  'أحسن وقت تبدأ فيه هو دلوقتي.'
];
const duas = [
  'اللهم ارزقنا راحة البال وسعة الرزق وحسن الخاتمة.',
  'يا رب افتح لنا أبواب الخير واصرف عنا كل شر.',
  'اللهم اجعل أيامنا الجاية أحلى من اللي فاتت.'
];
const azkar = [
  'سبحان الله وبحمده، سبحان الله العظيم.',
  'لا إله إلا الله وحده لا شريك له، له الملك وله الحمد وهو على كل شيء قدير.',
  'أستغفر الله العظيم وأتوب إليه.',
  'اللهم صل وسلم وبارك على سيدنا محمد.'
];
const facts = [
  'الأخطبوط عنده 3 قلوب.',
  'العسل ممكن يفضل صالح للأكل آلاف السنين.',
  'أسرع عضلة في جسم الإنسان هي عضلة العين.'
];
const truth = [
  'ايه أكتر موقف محرج حصلك؟',
  'ايه الحاجة اللي نفسك تعملها وخايف؟',
  'مين أول شخص بتكلمه لما تزعل؟'
];
const wouldYou = [
  'لو خيروك تسافر الماضي ولا المستقبل؟',
  'لو خيروك تبقى غني ومشهور ولا غني ومحدش يعرفك؟',
  'لو خيروك تعيش من غير موبايل أسبوع ولا من غير نت شهر؟'
];
const quiz = [
  { q: 'ما هي عاصمة اليابان؟', a: 'طوكيو' },
  { q: 'كم عدد ألوان قوس قزح؟', a: '7' },
  { q: 'من هو بطل أنمي Naruto؟', a: 'ناروتو' },
  { q: 'ما هو أكبر كوكب في المجموعة الشمسية؟', a: 'المشتري' },
  { q: 'كم دقيقة في الساعة؟', a: '60' }
];
const pick = arr => arr[Math.floor(Math.random() * arr.length)];

async function fetchJson(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return res.json();
}

async function askAI(prompt) {
  const key = process.env.OPENROUTER_API_KEY;
  if (!key) return 'ضيف مفتاح OpenRouter في إعدادات التشغيل الأول عشان الذكاء يشتغل.';
  const data = await fetchJson('https://openrouter.ai/api/v1/chat/completions', {
    method: 'POST',
    headers: {
      'Authorization': 'Bearer ' + key,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      model: process.env.AI_MODEL || 'openai/gpt-4o-mini',
      messages: [
        { role: 'system', content: 'رد بالعربي وبأسلوب بسيط ومفيد.' },
        { role: 'user', content: prompt }
      ]
    })
  });
  return data.choices?.[0]?.message?.content || 'معرفتش أرد دلوقتي، جرب تاني.';
}

function menuText() {
  return `🤖 *قائمة أوامر البوت*

🤖 *ذكاء اصطناعي*
${PREFIX}ذكاء سؤالك
${PREFIX}اسأل سؤالك
${PREFIX}ترجم كلام
${PREFIX}لخص كلام
${PREFIX}اكتب موضوع
${PREFIX}قصة موضوع
${PREFIX}شعر موضوع
${PREFIX}كود طلبك
${PREFIX}اشرح موضوع
${PREFIX}صحح جملة
${PREFIX}فكرة موضوع

🔎 *بحث وتحميل*
${PREFIX}بحث كلمة
${PREFIX}ويكي كلمة
${PREFIX}طقس مدينة
${PREFIX}يوتيوب اسم
${PREFIX}اغنية اسم
${PREFIX}فيديو اسم
${PREFIX}انمي اسم

🍥 *صور*
${PREFIX}صورةانمي
${PREFIX}خلفية
${PREFIX}ميمز
${PREFIX}لوجو اسم
${PREFIX}qr كلام

🎮 *ألعاب وتسلية*
${PREFIX}نرد
${PREFIX}عملة
${PREFIX}حجر حجر
${PREFIX}خمن
${PREFIX}رقم 50
${PREFIX}سؤال
${PREFIX}جاوب إجابتك
${PREFIX}حب اسم واسم
${PREFIX}حظ
${PREFIX}شخصيتي
${PREFIX}نكتة
${PREFIX}حكمة
${PREFIX}صراحة
${PREFIX}لوخيروك

📿 *دين ومعلومات*
${PREFIX}اية
${PREFIX}اذكار
${PREFIX}دعاء
${PREFIX}معلومة
${PREFIX}وقت
${PREFIX}تاريخ

🛠️ *أدوات*
${PREFIX}حاسبة 5+5
${PREFIX}عمر 2005
${PREFIX}كلمةسر 12

👑 *صاحب البوت*
${PREFIX}حالة
${PREFIX}سرعة
${PREFIX}تشغيل
${PREFIX}ايقاف
${PREFIX}بريفكس !
${PREFIX}اعادة`;
}

async function handle(sock, msg, text) {
  const jid = msg.key.remoteJid;
  const reply = async t => sock.sendMessage(jid, { text: t }, { quoted: msg });
  const sendImage = async (url, caption) =>
    sock.sendMessage(jid, { image: { url }, caption }, { quoted: msg });

  const body = text.slice(PREFIX.length).trim();
  const parts = body.split(/\s+/);
  const cmd = (parts.shift() || '').toLowerCase();
  const arg = parts.join(' ').trim();
  const ownerOnly = ['تشغيل', 'ايقاف', 'بريفكس', 'اعادة'];

  if (!enabled && cmd !== 'تشغيل') return;
  if (ownerOnly.includes(cmd) && !msg.key.fromMe) {
    return reply('الأمر ده لصاحب البوت بس.');
  }

  try {
    if (['اوامر', 'أوامر', 'menu', 'قائمة'].includes(cmd)) return reply(menuText());
    if (cmd === 'سرعة' || cmd === 'ping') return reply('🏓 البوت شغال وسرعته تمام.');
    if (cmd === 'حالة') {
      const mins = Math.floor((Date.now() - startedAt) / 60000);
      return reply(`✅ البوت شغال من ${mins} دقيقة.\nالبريفكس الحالي: ${PREFIX}`);
    }
    if (cmd === 'تشغيل') { enabled = true; return reply('✅ تم تشغيل البوت.'); }
    if (cmd === 'ايقاف') { enabled = false; return reply('⛔ تم إيقاف البوت.'); }
    if (cmd === 'بريفكس') {
      if (!arg) return reply('اكتب البريفكس الجديد بعد الأمر.');
      PREFIX = arg[0];
      return reply('✅ البريفكس الجديد: ' + PREFIX);
    }
    if (cmd === 'اعادة') {
      await reply('🔄 جاري إعادة تشغيل البوت...');
      setTimeout(() => process.exit(0), 1000);
      return;
    }

    const aiTemplates = {
      'ذكاء': arg,
      'اسأل': arg,
      'لخص': 'لخص الكلام ده ببساطة:\n' + arg,
      'اكتب': 'اكتب عن: ' + arg,
      'قصة': 'اكتب قصة قصيرة عن: ' + arg,
      'شعر': 'اكتب شعر قصير عن: ' + arg,
      'كود': 'اكتب كود لطلب ده واشرحه ببساطة:\n' + arg,
      'اشرح': 'اشرح ببساطة: ' + arg,
      'صحح': 'صحح الجملة دي لغويًا:\n' + arg,
      'فكرة': 'اديني أفكار حلوة عن: ' + arg
    };
    if (cmd in aiTemplates) {
      if (!arg) return reply('اكتب طلبك بعد الأمر.');
      return reply(await askAI(aiTemplates[cmd]));
    }
    if (cmd === 'ترجم') {
      if (!arg) return reply('اكتب الكلام اللي عايز تترجمه.');
      const isArabic = /[\u0600-\u06FF]/.test(arg);
      const pair = isArabic ? 'ar|en' : 'en|ar';
      const data = await fetchJson(
        'https://api.mymemory.translated.net/get?q=' +
        encodeURIComponent(arg) + '&langpair=' + pair
      );
      return reply(data.responseData?.translatedText || 'معرفتش أترجم دلوقتي.');
    }

    if (cmd === 'بحث') {
      if (!arg) return reply('اكتب كلمة البحث.');
      const data = await fetchJson(
        'https://api.duckduckgo.com/?format=json&no_html=1&q=' +
        encodeURIComponent(arg)
      );
      const topic = data.RelatedTopics?.find(x => x.Text)?.Text;
      return reply(data.AbstractText || topic ||
        'دور هنا:\nhttps://www.google.com/search?q=' + encodeURIComponent(arg));
    }
    if (cmd === 'ويكي') {
      if (!arg) return reply('اكتب اسم الحاجة اللي عايز تعرفها.');
      let data;
      try {
        data = await fetchJson('https://ar.wikipedia.org/api/rest_v1/page/summary/' +
          encodeURIComponent(arg));
      } catch {
        data = await fetchJson('https://en.wikipedia.org/api/rest_v1/page/summary/' +
          encodeURIComponent(arg));
      }
      return reply((data.title || arg) + '\n\n' + (data.extract || 'مش لاقي شرح.'));
    }
    if (cmd === 'طقس') {
      const city = arg || 'Cairo';
      const res = await fetch('https://wttr.in/' +
        encodeURIComponent(city) + '?format=3');
      return reply('🌤️ ' + (await res.text()).trim());
    }
    if (['يوتيوب', 'اغنية', 'فيديو'].includes(cmd)) {
      if (!arg) return reply('اكتب الاسم بعد الأمر.');
      const q = cmd === 'اغنية' ? arg + ' song' : arg;
      return reply('🎬 دوس على اللينك:\nhttps://www.youtube.com/results?search_query=' +
        encodeURIComponent(q));
    }
    if (cmd === 'انمي') {
      if (!arg) return reply('اكتب اسم الأنمي.');
      const data = await fetchJson('https://graphql.anilist.co', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: `query ($search: String) {
            Media(search: $search, type: ANIME) {
              title { english romaji } averageScore episodes seasonYear genres
            }
          }`,
          variables: { search: arg }
        })
      });
      const a = data.data?.Media;
      if (!a) return reply('مش لاقي الأنمي ده.');
      const title = a.title.english || a.title.romaji;
      return reply(`🍥 ${title}\n⭐ التقييم: ${a.averageScore ? a.averageScore / 10 : '—'}\n📺 الحلقات: ${a.episodes || '—'}\n📅 السنة: ${a.seasonYear || '—'}\n🏷️ النوع: ${(a.genres || []).join(', ')}`);
    }

    if (cmd === 'صورةانمي') {
      const type = pick(['waifu', 'neko', 'shinobu', 'megumin']);
      const data = await fetchJson('https://api.waifu.pics/sfw/' + type);
      return sendImage(data.url, '🍥 صورة أنمي');
    }
    if (cmd === 'خلفية') {
      return sendImage('https://picsum.photos/seed/' + Date.now() + '/1080/1920',
        '🖼️ خلفية جديدة');
    }
    if (cmd === 'ميمز') {
      const data = await fetchJson('https://meme-api.com/gimme');
      return sendImage(data.url, data.title || '😂 ميمز');
    }
    if (cmd === 'لوجو') {
      if (!arg) return reply('اكتب الاسم اللي عايزه في اللوجو.');
      return sendImage(
        'https://placehold.co/1024x1024/111827/ffffff/png?text=' +
        encodeURIComponent(arg), '🎨 لوجو ' + arg);
    }
    if (cmd === 'qr') {
      if (!arg) return reply('اكتب الكلام أو اللينك بعد الأمر.');
      return sendImage(
        'https://api.qrserver.com/v1/create-qr-code/?size=512x512&data=' +
        encodeURIComponent(arg), '📷 QR جاهز');
    }

    if (cmd === 'نكتة') return reply('😂 ' + pick(jokes));
    if (cmd === 'حكمة') return reply('💡 ' + pick(wisdom));
    if (cmd === 'دعاء') return reply('🤲 ' + pick(duas));
    if (cmd === 'اذكار') return reply('📿 ' + pick(azkar));
    if (cmd === 'معلومة') return reply('🧠 ' + pick(facts));
    if (cmd === 'صراحة') return reply('🎤 ' + pick(truth));
    if (cmd === 'لوخيروك') return reply('🤔 ' + pick(wouldYou));
    if (cmd === 'اية') {
      const n = Math.floor(Math.random() * 6236) + 1;
      const data = await fetchJson(
        'https://api.alquran.cloud/v1/ayah/' + n + '/ar.alafasy');
      const a = data.data;
      return reply(`📖 ${a.text}\n\nسورة ${a.surah.name} - آية ${a.numberInSurah}`);
    }
    if (cmd === 'وقت') {
      return reply('🕐 الوقت دلوقتي: ' + new Date().toLocaleTimeString('ar-EG', {
        timeZone: 'Africa/Cairo'
      }));
    }
    if (cmd === 'تاريخ') {
      return reply('📅 التاريخ النهارده: ' + new Date().toLocaleDateString('ar-EG', {
        timeZone: 'Africa/Cairo', weekday: 'long', day: 'numeric',
        month: 'long', year: 'numeric'
      }));
    }

    if (cmd === 'نرد') return reply('🎲 طلعلك رقم: ' + (Math.floor(Math.random() * 6) + 1));
    if (cmd === 'عملة') return reply('🪙 طلع: ' + pick(['ملك', 'كتابة']));
    if (cmd === 'حظ') return reply('🍀 حظك النهارده: ' + Math.floor(Math.random() * 101) + '%');
    if (cmd === 'شخصيتي') {
      return reply('✨ شخصيتك: ' + pick([
        'هادي بس دماغك شغالة على طول.',
        'اجتماعي وبتحب الضحك.',
        'عنيد بس قلبك طيب.',
        'ذكي وبتحب تجرب حاجات جديدة.'
      ]));
    }
    if (cmd === 'حب') {
      if (!arg) return reply('اكتب اسمين بعد الأمر.');
      let hash = 0;
      for (const ch of arg) hash = (hash * 31 + ch.charCodeAt(0)) % 101;
      return reply(`❤️ نسبة الحب بين ${arg} هي ${hash}%`);
    }
    if (cmd === 'حجر') {
      const choices = ['حجر', 'ورقة', 'مقص'];
      const mine = pick(choices);
      if (!choices.includes(arg)) return reply('اكتب: ' + PREFIX + 'حجر حجر أو ورقة أو مقص');
      let result = 'تعادل 🤝';
      if ((arg === 'حجر' && mine === 'مقص') ||
          (arg === 'ورقة' && mine === 'حجر') ||
          (arg === 'مقص' && mine === 'ورقة')) result = 'انت كسبت 🎉';
      else if (arg !== mine) result = 'أنا كسبت 😎';
      return reply(`انت اخترت ${arg}، وأنا اخترت ${mine}.\n${result}`);
    }
    if (cmd === 'خمن') {
      guessState.set(jid, Math.floor(Math.random() * 100) + 1);
      return reply('🎯 خمنت رقم من 1 لحد 100. اكتب ' + PREFIX + 'رقم وبعده تخمينك.');
    }
    if (cmd === 'رقم') {
      const target = guessState.get(jid);
      const guess = parseInt(arg, 10);
      if (!target) return reply('ابدأ اللعبة الأول بـ ' + PREFIX + 'خمن');
      if (guess === target) {
        guessState.delete(jid);
        return reply('🎉 صح! الرقم كان ' + target);
      }
      return reply(guess < target ? '⬆️ الرقم أكبر من كده.' : '⬇️ الرقم أصغر من كده.');
    }
    if (cmd === 'سؤال') {
      const item = pick(quiz);
      quizState.set(jid, item.a);
      return reply('❓ ' + item.q + '\nجاوب بـ ' + PREFIX + 'جاوب وبعده إجابتك.');
    }
    if (cmd === 'جاوب') {
      const answer = quizState.get(jid);
      if (!answer) return reply('ابدأ بـ ' + PREFIX + 'سؤال الأول.');
      if (arg.trim() === answer) {
        quizState.delete(jid);
        return reply('🎉 إجابة صح!');
      }
      return reply('❌ غلط، جرب تاني.');
    }

    if (cmd === 'حاسبة') {
      const expr = arg.replace(/×/g, '*').replace(/÷/g, '/').replace(/\^/g, '**');
      if (!/^[0-9+\-*/().\s%*]+$/.test(expr)) return reply('اكتب عملية حسابية صح.');
      const result = Function('"use strict"; return (' + expr + ')')();
      return reply('🧮 الناتج: ' + result);
    }
    if (cmd === 'عمر') {
      const year = parseInt(arg, 10);
      if (!year || year < 1900) return reply('اكتب سنة ميلادك، مثال: ' + PREFIX + 'عمر 2005');
      return reply('🎂 عمرك تقريبًا: ' + (new Date().getFullYear() - year) + ' سنة.');
    }
    if (cmd === 'كلمةسر') {
      const len = Math.min(32, Math.max(6, parseInt(arg, 10) || 12));
      const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789!@#$%';
      let pass = '';
      for (let i = 0; i < len; i++) pass += chars[Math.floor(Math.random() * chars.length)];
      return reply('🔐 كلمة السر: ' + pass);
    }

    return reply('مش عارف الأمر ده. اكتب ' + PREFIX + 'اوامر عشان تشوف القائمة.');
  } catch (e) {
    console.log(e);
    return reply('حصلت مشكلة، جرب تاني بعد ثواني.');
  }
}

async function startBot() {
  const { state, saveCreds } = await useMultiFileAuthState('session');
  const { version } = await fetchLatestBaileysVersion();
  const sock = makeWASocket({
    version,
    auth: state,
    logger: pino({ level: 'silent' }),
    browser: ['Ubuntu', 'Chrome', '20.0.04'],
    printQRInTerminal: false
  });

  sock.ev.on('creds.update', saveCreds);

  if (PHONE && !sock.authState.creds.registered && !pairingRequested) {
    pairingRequested = true;
    setTimeout(async () => {
      try {
        const code = await sock.requestPairingCode(PHONE);
        console.log('Pairing code:', code);
      } catch (e) {
        pairingRequested = false;
        console.log('Pairing error:', e.message);
      }
    }, 3000);
  }

  sock.ev.on('connection.update', update => {
    const { connection, lastDisconnect } = update;
    if (connection === 'open') console.log('WhatsApp bot connected');
    if (connection === 'close') {
      const status = lastDisconnect?.error?.output?.statusCode;
      console.log('Connection closed:', status);
      if (status !== DisconnectReason.loggedOut) {
        pairingRequested = false;
        setTimeout(startBot, 3000);
      }
    }
  });

  sock.ev.on('messages.upsert', async ({ messages, type }) => {
    if (type !== 'notify') return;
    for (const msg of messages) {
      if (!msg.message) continue;
      const jid = msg.key.remoteJid;
      if (!jid || jid === 'status@broadcast') continue;
      const text =
        msg.message.conversation ||
        msg.message.extendedTextMessage?.text ||
        msg.message.imageMessage?.caption ||
        msg.message.videoMessage?.caption ||
        '';
      if (text.startsWith(PREFIX)) await handle(sock, msg, text);
    }
  });
}

startBot().catch(e => console.log('Start error:', e));
