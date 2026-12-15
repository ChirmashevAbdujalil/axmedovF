# 🎓 IjtimoiyFaollik.uz — Ijtimoiy faollik indeksi platformasi

Bu platforma talabalarga o'quv yili oxiridagi **“Ijtimoiy faollik indeksi — Grantni qayta taqsimlash”** tanloviga hujjat tayyorlashda yordam beradi. Platforma **to'liq bepul**.

Talaba tadbirlari haqidagi ma'lumotni shaklga kiritadi. Platforma ularni namunaviy shablon asosida **Word (.docx)** va **PDF** hujjatga aylantiradi. Bitta yo'nalishdagi barcha tadbirlar bitta umumiy hujjatga yig'iladi, har bir tadbir alohida sahifadan boshlanadi.

## Imkoniyatlar

### Talaba uchun

- **Ro'yxatdan o'tish.** Talaba quyidagilarni kiritadi: username, familiya, ism, telefon, fakultet, tyutor, bosqich (1, 2, 3, 4 yoki magistratura) va parol.
  - Tyutorlar ro'yxati tanlangan fakultetga qarab avtomatik filtrlanadi.
- **Profil.** Barcha ma'lumotlarni tahrirlash, profil rasmi qo'yish va parolni o'zgartirish mumkin. Rasm avtomatik kvadrat qilib qirqiladi.
- **Hujjatlarni shakllantirish bo'limi.**
  - Avval o'quv yili tanlanadi (2026-2027).
  - Yo'nalishlar kartochkalar ko'rinishida chiqadi. Har birida nechta sahifa borligi, "Qo'shish", "Ko'rish", Word va PDF tugmalari bor.
  - Har bir hujjat uchun talaba quyidagilarni kiritadi:
    - sarlavha;
    - umumiy ma'lumot (200 so'zgacha, jonli so'z hisoblagichi bilan);
    - jadval uchun tadbir nomi, o'tkazilgan joy va tashkil etishdagi o'rni;
    - Link;
    - 6 tagacha rasm (drag & drop, oldindan ko'rish bilan).
  - "Fakultet dekani", "Dekan o'rinbosari", "Tyutor" va "Talaba" imzolari profildan avtomatik olinadi.
  - Yo'nalish nomi hujjatning yuqori o'ng burchagiga yoziladi.
  - Bir yo'nalishdagi hujjatlar bitta umumiy faylga birlashadi. Yangi qo'shilgan tadbir oldingilarning davomiga, yangi sahifadan yoziladi.
  - Hujjatni tahrirlash, o'chirish va rasmlarini almashtirish mumkin.
  - **Barcha yo'nalishlarni bitta faylda** (Word yoki PDF) yuklab olish ham mumkin.
  - **Brauzerda ko'rish (👁 Ko'rish).** Hujjat yuklab olinmasdan A4 sahifalar ko'rinishida ochiladi. Sahifalar orasida o'tish (‹ › yoki klaviaturadagi ← →), kattalashtirish va kichraytirish mumkin. Telefonda sahifa ekranga moslanadi. Sahifaga sig'masligi mumkin bo'lgan tadbirlar ⚠️ belgisi bilan ko'rsatiladi.
  - **Sahifalar tartibi.** Tadbir kartasini ⠿ dastagidan sudrab yoki ↑ ↓ tugmalari bilan joyini almashtirish mumkin. Tartib avtomatik saqlanadi, Word va PDF ham shu tartibda chiqadi.
  - **Nusxa olish (⧉ Nusxa).** Tadbirdan rasmlari bilan birga nusxa olinadi va nusxa asl tadbirning darhol ortidan joylashadi.
- **Kabinet.** Statistika, yo'nalishlar bo'yicha jarayon foizi, tayyorgarlik ro'yxati va so'nggi hujjatlar ko'rsatiladi.

### Telegram orqali majburiy obuna

1. Talaba "Botga o'tish" tugmasini bosadi va maxsus bir martalik havola (`?start=<token>`) bilan botga o'tadi.
2. Bot START bosgan foydalanuvchini platformadagi akkauntga bog'laydi. Bitta Telegram akkaunt faqat bitta platforma akkauntiga bog'lanadi.
3. Bot admin kiritgan kanallarning har biriga a'zolikni `getChatMember` orqali tekshiradi va natijani bazaga yozadi.
4. Platforma sahifasi har 3 soniyada holatni so'raydi. Tasdiqlangach, bo'lim avtomatik ochiladi.
5. Talaba kanallardan birortasidan chiqib ketsa, platforma buni keyingi tekshiruvda aniqlaydi va **"Siz bu funksiyadan foydalana olmaysiz, chunki siz ushbu kanaldan chiqib ketgansiz"** degan xabarni chiqaradi. Bu tekshiruv bo'limga har kirganda bo'ladi, standart holatda 60 soniyalik kesh bilan.
6. Bu vaqtda talabaning **hech qanday ma'lumoti o'chmaydi**. Kanalga qayta a'zo bo'lganidan keyin bo'lim yana ochiladi.

### Admin panel (`/admin/`)

| Bo'lim | Nima qilinadi |
|---|---|
| **Fakultetlar** | Fakultet nomi, dekan va dekan o'rinbosarining imzo uchun ismi (masalan, `S.Ahmadjonov`). Tyutorlar shu sahifaning o'zida qo'shiladi |
| **Tyutorlar** | Fakultetga biriktirilgan tyutorlar |
| **Ijtimoiy faollik yo'nalishlari** | Nomi, emoji, talabalar uchun izoh, tartibi, faol yoki faol emasligi |
| **O'quv yillari** | Masalan, `2026-2027`. Qaysi biri standart ekanini belgilash mumkin |
| **Telegram kanallar** | Majburiy obuna kanallari. "Bot kanalda admin ekanini tekshirish" amali ham bor |
| **Telegram bog'lanishlar** | Kim bog'langani va a'zolik holati. Obunani qo'lda qayta tekshirish mumkin |
| **Talabalar** | Qidiruv, filtrlar va **CSV (Excel) eksport** |
| **Hujjatlar** | Barcha hujjatlar. Tanlanganlarini bitta Word faylga yuklab olish mumkin |

### 👥 Rollar: dekan va tyutor

| Rol | Nima qila oladi |
|---|---|
| **Talaba** | Hujjat tayyorlaydi; tasdiqlash boshlangach — sahifalari holati, tyutor izohi va tekshirish kodini ko‘radi |
| **Tyutor** | O‘z talabalarining barcha sahifalarini ko‘radi, Word/PDF yuklaydi; tasdiqlash muddatida **tasdiqlaydi yoki izoh bilan rad etadi** |
| **Dekan** | O‘z fakultetining barcha talabalari, sahifalari, holatlari va statistikasini ko‘radi (tasdiqlamaydi) |
| **Admin** | Hamma narsa + tasdiqlash muddatini belgilash |

**Login-parol berish.** Admin panel → *Fakultetlar* (dekanlar uchun) yoki *Tyutorlar* → kerakli qatorlarni belgilang → amal: **“🔑 … login-parol yaratish (Excel)”**. Excel faylga login va vaqtinchalik parollar yoziladi — har kimga o‘zinikini bering. Birinchi kirishda har kim o‘z parolini o‘rnatadi. Parolni unutganlar uchun — “PAROLINI YANGILASH” amali. Terminal orqali hammasiga birdan:

```bash
python manage.py create_staff_accounts --url https://SAYTINGIZ/accounts/login/
```

### ✅ Tyutor tasdiqlashi va tekshirish kodi

1. **Muddatni faqat admin belgilaydi:** Admin panel → *O‘quv yillari* → “Tasdiqlash boshlanadi” (ixtiyoriy: “tugaydi”).
2. **Muddatgacha** talabalarga tasdiqlash haqida hech narsa ko‘rinmaydi, hujjatda ham belgi chiqmaydi; tyutor sahifalarni faqat ko‘ra oladi.
3. **Muddat kelgach** tyutor “Talabalarim” bo‘limida har bir sahifani ✅ tasdiqlaydi yoki ❌ izoh bilan rad etadi (yoki hammasini birdan tasdiqlaydi). Talabaga Telegram bot orqali xabar boradi.
4. Talaba umumiy hujjatni istalgan payt yuklaydi: **tasdiqlangan** sahifa pastida — 6 belgili tekshirish kodi (masalan `K7P2QX`, harf va raqam aralash) va QR kod; **tasdiqlanmagan** sahifa pastida — “TASDIQLANMAGAN”.
5. Talaba tasdiqlangan sahifani o‘zgartirsa — tasdiq va kod bekor bo‘ladi, sahifa qayta tekshiruvga tushadi. Rad etilgan sahifani tuzatsa ham qayta tekshiruvga yuboriladi.
6. **Ochiq tekshirish sahifasi** `/tekshirish/` — login talab qilinmaydi. Kod kiritilsa yoki QR skanerlansa, talaba, fakultet, yo‘nalish, tadbir, tasdiqlagan tyutor va sana ko‘rsatilgan **ma’lumotnoma** chiqadi (chop etish mumkin). Taxmin qilib kod topishning oldini olish uchun bitta IP’dan 10 daqiqada 30 tadan ortiq urinishga ruxsat yo‘q.

> Hujjatdagi tekshirish manzili `SITE_URL` sozlamasidan olinadi — serverda `.env` faylida `SITE_URL=https://saytingiz.uz` to‘g‘ri yozilganiga ishonch hosil qiling.

### 📊 Statistika (`/statistika/`)

Har kim faqat o‘ziga tegishli doirani ko‘radi — boshqasini so‘rasa ham (havola yoki Excel orqali) ko‘rsatilmaydi:

| Kim | Nimani ko‘radi | Asosiy kesim |
|---|---|---|
| Bosh admin / xodim (`is_staff`) | barcha fakultetlar; fakultet → tyutor → guruh bo‘yicha chuqurlashish | fakultetlar |
| Dekan | faqat o‘z fakulteti (🔒); tyutor va guruh bo‘yicha filtr | tyutorlar |
| Tyutor | faqat o‘ziga biriktirilgan talabalar (🔒); guruh bo‘yicha filtr | guruhlar |

- **Filtrlar:** o‘quv yili, fakultet, tyutor, guruh, bosqich. Diagrammadagi nomni bossangiz — o‘sha kesimga chuqurroq kirasiz.
- **Asosiy ko‘rsatkichlar:** talabalar (+ shu haftada), faol talabalar ulushi, sahifalar (+ shu haftada, o‘rtacha), tyutor tasdiqlashi (✅ / ⏳ / ❌).
- **Haftalik dinamika** (so‘nggi 16 hafta): qo‘shilgan sahifalar, ro‘yxatdan o‘tganlar, tyutor qarorlari.
- **Kesimlar:** sahifalar soni, faollik ulushi, tasdiqlash holati; faollik taqsimoti (necha talaba nechtadan sahifa tayyorlagan); yo‘nalishlar va qamrov (**⚠ Sust** yo‘nalishlar); kesim × yo‘nalish issiqlik xaritasi; bosqichlar; tyutorlar (faollik va tekshirish holati).
- **E’tibor talab qiladi:** hali boshlamaganlar, rad etilgan sahifasi borlar, tekshirilmagan sahifasi borlar, Telegram’siz talabalar — bosilganda talabalar jadvali shu bo‘yicha saralanadi.
- **Talabalar jadvali:** qidiruv, saralash, har bir talabaning sahifalari, holati va oxirgi faolligi.
- **Excel eksport** (tanlangan filtr bo‘yicha): Umumiy, Fakultetlar, Yo‘nalishlar, Kesim×yo‘nalish, Tyutorlar, Talabalar, Bosqichlar, Dinamika.
- **Tyutor paneli** (“Talabalarim”) da ham ixcham **📊 Statistikam** bo‘limi bor: haftalik dinamika, “E’tibor talab qiladi” (bosilsa — pastdagi ro‘yxat shu holat bo‘yicha filtrlanadi), faol talabalar va tekshirilgan sahifalar ulushi, guruhlar faolligi va tasdiqlash holati. Faqat tyutorning o‘z talabalari hisoblanadi.

### 📲 Telefonga o'rnatish (PWA)

Sayt telefonga oddiy ilova kabi, o'z ikonkasi bilan o'rnatiladi.

- **Android va kompyuterda (Chrome, Edge):** menyuda yoki bosh sahifada **"📲 Telefonga o'rnatish"** tugmasini bosing.
- **iPhone'da (Safari):** shu tugma bosilganda qisqa yo'riqnoma chiqadi: "Ulashish" → "Bosh ekranga qo'shish".

PWA ishlashi uchun sayt **HTTPS** orqali ochilishi kerak. ahost.uz'dagi bepul SSL sertifikati bunga yetadi. Internet bo'lmasa, ilova "Internet aloqasi yo'q" sahifasini ko'rsatadi. Shaxsiy sahifalar keshda saqlanmaydi.

### Hujjat formati

Hujjat namunaviy faylga mos keladi:

- **Sahifa:** A4. Hoshiyalar: chapda 3 sm, o'ngda 1,5 sm, yuqori va pastda 2 sm.
- **Shrift:** Times New Roman, 14 pt.
- **Yuqori qator:** chapda *“Ijtimoiy faollik indeksini baholash mezoni”*, o'ngda yo'nalish nomi (qalin, kursiv).
- **Sarlavha** va **MA'LUMOT** markazda, qalin. Matn eni bo'yicha tekislangan, xatboshi 1,25 sm.
- **Jadval:** 3 ustun. Sarlavha qatori `#B4C6E7` rangda, matn 12 pt.
- **Link:** bosiladigan giperhavola.
- **Rasmlar:**
  - hammasi bir xil 3:2 nisbatda qirqiladi va siqiladi;
  - qatorlarga avtomatik joylashadi: 1 ta, 2 ta, 3 ta yoki 3+3;
  - o'lchami sahifada qolgan joyga qarab tanlanadi, shuning uchun 200 so'zlik matn va 6 ta rasm bilan ham har bir tadbir odatda **bitta sahifaga sig'adi**.
- **Imzolar** bloki ikki sahifaga bo'linib ketmaydi.
- PDF LibreOffice orqali yaratiladi, shuning uchun Word'dagi ko'rinish aynan saqlanadi.

## 🧭 Boshqaruv paneli (bosh admin)

Superuser saytga kirganda to‘g‘ridan-to‘g‘ri **Boshqaruv paneli** (`/boshqaruv/`) ochiladi — Django admin'ga kirmasdan hamma narsani shu yerdan boshqarish mumkin:

| Bo‘lim | Imkoniyatlar |
|---|---|
| **Umumiy ko‘rinish** | **Tasdiqlash muddati** (boshlanish/tugash, “Hozirdan boshlash”, “Hozir yakunlash”, “Muddatni olib tashlash”, tezkor sanalar), ko‘rsatkichlar, tizim tayyorligi ro‘yxati, so‘nggi talabalar va qarorlar |
| **O‘quv yillari** | qo‘shish/tahrirlash, faol va standart yilni bir bosishda almashtirish |
| **Yo‘nalishlar** | qo‘shish/tahrirlash, ↑↓ tartib, faol/nofaol |
| **Fakultetlar va dekanlar** | imzo uchun ismlar, dekan logini yaratish yoki parolini yangilash, hamma dekanlarga Excel |
| **Tyutorlar** | qidiruv va filtr, qo‘shish/tahrirlash, login yaratish, parolni yangilash, loginsizlarga Excel |
| **Foydalanuvchilar** | rol bo‘yicha ko‘rish, tahrirlash (rol, fakultet, tyutor), bloklash, unutilgan parolni tiklash |
| **Telegram kanallar** | majburiy obuna kanallari, bot adminligini tekshirish |

Faol/standart almashtirgichlar sahifa yangilanmasdan saqlanadi. Hujjati bor yozuvlarni o‘chirib bo‘lmaydi (ma’lumot yo‘qolmasligi uchun) — ularni “faol emas” qiling. Kamdan-kam kerak bo‘ladigan sozlamalar uchun “Kengaytirilgan admin” (Django admin) ham saqlangan.

## 🚀 Serverga joylash (ahost.uz)

Bosqichma-bosqich qo'llanma: **[DEPLOY_AHOST.md](DEPLOY_AHOST.md)**. U oddiy cPanel hostingni ham, VPS'ni ham qamrab oladi.

Serverda bot **saytning ichida (webhook)** ishlaydi, alohida jarayon kerak emas. `SITE_URL` `https://` bilan boshlansa, webhook avtomatik o'rnatiladi. Holatni saytdagi **🤖 Bot holati** sahifasida ko'rish mumkin (faqat adminlar uchun).

PDF serverda LibreOffice bo'lmasa ham yaratiladi: u holda platforma sof Python (reportlab) generatoriga o'tadi va Word'dagi joylashuvni takrorlaydi.

## Ishga tushirish (lokal)

```bash
python -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

`.env` faylida `DJANGO_DEBUG=True` qiling va bot ma'lumotlarini kiriting.

```bash
python manage.py migrate
```

```bash
python manage.py load_initial
```

Bu buyruq fakultetlar, tyutorlar, yo'nalishlar va o'quv yilini `data/initial.json` faylidan yuklaydi.

```bash
python manage.py createsuperuser
```

```bash
python manage.py runserver
```

Boshqa terminalda botni ishga tushiring:

```bash
python manage.py runbot
```

PDF ishlashi uchun serverda **LibreOffice** o'rnatilgan bo'lishi kerak. Ubuntu'da:

```bash
sudo apt install libreoffice-writer fonts-liberation
```

## Telegram botni sozlash

1. [@BotFather](https://t.me/BotFather) orqali bot yarating. Tokenni `TELEGRAM_BOT_TOKEN` ga, bot username'ini `TELEGRAM_BOT_USERNAME` ga yozing.
2. **Botni har bir majburiy kanalga ADMIN qilib qo'shing.** Busiz Telegram a'zolikni tekshirishga ruxsat bermaydi.
3. Admin panel → *Telegram kanallar* bo'limiga kanalni qo'shing:
   - `chat_id`: `@kanal_username`, yopiq kanal uchun esa `-100...`;
   - `url`: `https://t.me/...`.
4. "Bot kanalda admin ekanini tekshirish" amali bilan sozlamani tekshiring.
5. Botni ishga tushirishning ikki usuli bor:
   - **Lokal kompyuterda** (`SITE_URL=http://...`): `python manage.py runbot`
   - **Serverda** (`SITE_URL=https://...`): hech narsa qilish kerak emas, sayt webhookni o'zi o'rnatadi va bot sayt ichida ishlaydi.
6. Ixtiyoriy: barcha obunalarni muntazam qayta tekshirish uchun cron qo'shing:

```bash
*/30 * * * * cd /app && python manage.py recheck_subscriptions
```

## Fakultet va tyutorlar ro'yxatini kiritish

Ikki usul bor:

1. **Admin panel** orqali qo'lda kiritish.
2. **`data/initial.json`** faylini tahrirlash. Unda Andijon davlat texnika institutining 5 ta fakulteti va 24 ta tyutori (telefon raqamlari bilan) kiritilgan. Dekan va dekan o'rinbosari imzolari hali bo'sh. Fayl tuzilishi:

```json
{
  "faculties": [
    {"name": "Fakultet nomi", "dean_name": "S.Ahmadjonov", "deputy_dean_name": "G.Yusupova",
     "tutors": [{"last_name": "Norboyev", "first_name": "Adaxamjon", "phone": "+998914919009"}]}
  ]
}
```

Keyin quyidagi buyruqni ishga tushiring:

```bash
python manage.py load_initial
```

Buyruqni qayta ishga tushirish xavfsiz: mavjud ma'lumotlar o'chmaydi. Fayldagi bo'sh dekan maydonlari admin panelda kiritilgan qiymatni ham o'chirmaydi.

Ro'yxatdan chiqarilgan tyutor yoki fakultetni yashirish uchun `--sync` bilan ishga tushiring:

```bash
python manage.py load_initial --sync
```

`--sync` faylda yo'q fakultet va tyutorlarni o'chirmaydi, faqat "faol emas" qiladi. Ularga biriktirilgan talabalarning ma'lumotlari saqlanib qoladi.

## Docker bilan ishga tushirish

```bash
cp .env.example .env
```

`.env` faylini to'ldiring, keyin:

```bash
docker compose up -d --build
```

```bash
docker compose exec web python manage.py load_initial
```

```bash
docker compose exec web python manage.py createsuperuser
```

Docker image ichida LibreOffice ham bor, shuning uchun PDF darhol ishlaydi.

## Testlar

```bash
python manage.py test tests
```

Testlar quyidagilarni tekshiradi:

- ro'yxatdan o'tish va fakultet–tyutor mosligi;
- bot orqali bog'lanish va bir martalik token;
- kanalga a'zo bo'lish, chiqib ketish va qayta a'zo bo'lish (ma'lumotlar saqlanib qolishi bilan);
- 200 so'z va 6 ta rasm cheklovlari;
- boshqa talabaning hujjatiga kira olmaslik;
- Word hujjatning tuzilishi;
- sahifalarni tartiblash va nusxa olish;
- hujjatni brauzerda ko'rish;
- statistika hisob-kitoblari, dekanat xodimining ruxsatlari va Excel eksport;
- PWA manifesti va service worker.

## Loyiha tuzilishi

```
config/      — sozlamalar, URL'lar
accounts/    — foydalanuvchi, fakultet, tyutor, ro'yxatdan o'tish, profil
tg/          — Telegram kanallar, bot, obunani tekshirish
reports/     — o'quv yili, yo'nalish, hujjatlar, Word/PDF generator (docgen.py)
stats/       — statistika (admin, dekan, tyutor) va Excel eksport
review/      — tyutor tekshiruvi, dekan paneli, ochiq tekshirish sahifasi (/tekshirish/)
core/        — bosh sahifa, kabinet, PWA (manifest, sw.js), load_initial buyrug'i
templates/   — HTML shablonlar
static/      — CSS va JS
data/        — boshlang'ich ma'lumotlar (initial.json)
tests/       — avtomatik testlar
```
