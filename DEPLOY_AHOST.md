# 🚀 ahost.uz'ga joylash qo'llanmasi

Platforma ahost.uz'ning ikki turdagi tarifida ishlaydi:

| | **A. Oddiy hosting (cPanel)** | **B. VPS server** |
|---|---|---|
| Bot | Sayt ichida (webhook) | Sayt ichida (webhook) |
| Alohida bot jarayoni | Kerak emas | Kerak emas |
| PDF | Sof Python orqali (reportlab) | LibreOffice orqali; o'rnatilmagan bo'lsa reportlab |
| Qiyinligi | Oson | O'rtacha |

## Bot qanday doimiy ishlaydi?

Bot **webhook** rejimida ishlaydi. Talaba botga yozganda, Telegram xabarni to'g'ridan-to'g'ri saytingizdagi maxfiy manzilga yuboradi (`https://sayt/telegram/webhook/...`). Sayt xabarni qabul qiladi, ishlaydi va javob qaytaradi.

Shuning uchun:

- **alohida bot jarayoni kerak emas** — sayt ishlab tursa, bot ham ishlaydi;
- sayt ishga tushganda webhook **avtomatik o'rnatiladi**;
- server qayta yuklansa ham, sayt bilan birga bot ham qayta ishga tushadi.

Faqat bitta shart bor: sayt **https://** (SSL sertifikat bilan) ochilishi kerak. Telegram webhookni faqat https manzilga yuboradi.

---

## A. Oddiy hosting (cPanel → "Setup Python App")

### 1. Domen va SSL

1. Domenni hostingga ulang.
2. cPanel → **SSL/TLS Status** (yoki **Let's Encrypt**) bo'limida domen uchun bepul SSL o'rnating.
3. Sayt `https://` bilan ochilishini tekshiring.

### 2. Fayllarni yuklash

1. GitHub'dan loyihani ZIP qilib yuklab oling: **Code → Download ZIP**.
2. cPanel → **File Manager** ni oching. Uy papkangizda (`/home/LOGIN/`) `faollik` degan papka yarating.
3. ZIP'ni shu papkaga yuklang va **Extract** qiling. Fayllar to'g'ridan-to'g'ri `faollik/` ichida turishi kerak: `manage.py`, `passenger_wsgi.py`, `config/` va boshqalar.

> **`public_html` ichiga yuklamang** — u yerdagi fayllar internetga ochiq bo'ladi.

### 3. Python ilovasini yaratish

cPanel → **Setup Python App** → **Create Application**:

| Maydon | Qiymat |
|---|---|
| Python version | Eng yangisini tanlang (3.10 va undan yuqorisi tavsiya etiladi; 3.8 ham ishlaydi) |
| Application root | `faollik` |
| Application URL | domeningiz (masalan `ijtimoiyfaollik.uz`) |
| Application startup file | `passenger_wsgi.py` |
| Application Entry point | `application` |

**Create** tugmasini bosing.

### 4. Sozlamalar (`.env` fayli)

File Manager'da `faollik/` papkasida **`.env`** nomli yangi fayl yarating va quyidagini yozing. Qiymatlarni o'zingiznikiga almashtiring:

```
DJANGO_SECRET_KEY=bu-yerga-50-belgili-tasodifiy-satr
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=ijtimoiyfaollik.uz,www.ijtimoiyfaollik.uz
DJANGO_CSRF_TRUSTED_ORIGINS=https://ijtimoiyfaollik.uz,https://www.ijtimoiyfaollik.uz
SITE_URL=https://ijtimoiyfaollik.uz

TELEGRAM_BOT_TOKEN=BotFather-bergan-token
TELEGRAM_BOT_USERNAME=IjtimoiyProBot
TELEGRAM_WEBHOOK_SECRET=yana-bir-tasodifiy-satr

AUTO_MIGRATE=True
ADMIN_USERNAME=admin
ADMIN_PASSWORD=Kuchli-Parol-2026
```

- `DJANGO_SECRET_KEY` va `TELEGRAM_WEBHOOK_SECRET` uchun istalgan uzun tasodifiy harf-raqamlar yozing. Ularni hech kimga bermang.
- `AUTO_MIGRATE=True` bo'lsa, sayt birinchi marta ishga tushganda o'zi:
  - bazani yaratadi;
  - fakultet va tyutorlarni yuklaydi;
  - admin akkauntni yaratadi.

  Shuning uchun terminal kerak bo'lmaydi.

### 5. Kutubxonalarni o'rnatish

**Setup Python App** sahifasida ilovangizni oching:

1. **Configuration files** maydoniga `requirements.txt` ni qo'shing (**Add**).
2. **Run Pip Install** tugmasini bosing.

### 6. Ishga tushirish

1. **Restart** tugmasini bosing.
2. `https://ijtimoiyfaollik.uz` ni oching. Birinchi ochilish 10–20 soniya davom etishi mumkin, chunki shu payt baza yaratiladi.
3. `https://ijtimoiyfaollik.uz/admin` sahifasiga `.env` dagi `ADMIN_USERNAME` va `ADMIN_PASSWORD` bilan kiring.
4. Saytning chap menyusidagi **🤖 Bot holati** sahifasini oching:
   - "Webhook — bot sayt ichida ishlaydi" yozuvi va ✅ **to'g'ri** belgisi chiqishi kerak;
   - chiqmasa, **"Webhookni o'rnatish"** tugmasini bosing.

### 7. Kanallar

1. Telegram'da botni har bir majburiy kanalga **admin** qilib qo'shing.
2. Admin panel → **Telegram kanallar** bo'limiga kanalni kiriting.
3. **Bot holati** sahifasida har bir kanal yonida ✅ **bot admin** chiqishi kerak.

### 8. Xavfsizlik

Hammasi ishlagach, `.env` faylidan `ADMIN_PASSWORD=` qatoridagi parolni o'chiring. Admin akkaunt allaqachon yaratilgan, parol endi kerak emas.

### 9. Ixtiyoriy: obunalarni muntazam tekshirish

Platforma obunani talaba bo'limga har kirganda tekshiradi. Shuning uchun bu sozlama majburiy emas.

Barcha talabalarni fonda ham tekshirib turish uchun cPanel → **Cron Jobs** bo'limida har 30 daqiqaga quyidagi buyruqni qo'shing. `LOGIN` va Python versiyasini o'zingiznikiga moslang (to'g'ri yo'l Setup Python App sahifasining tepasida ko'rsatiladi):

```bash
cd /home/LOGIN/faollik && /home/LOGIN/virtualenv/faollik/3.11/bin/python manage.py recheck_subscriptions
```

### Yangilash (keyingi versiyalar)

1. Yangi fayllarni yuklab, eskilarining ustiga yozing. **`.env`, `db.sqlite3` va `media/` ni o'chirmang!**
2. **Run Pip Install** → **Restart**. `AUTO_MIGRATE=True` bo'lsa, baza o'zi yangilanadi.

### Zaxira nusxa

Barcha ma'lumotlar ikki joyda saqlanadi:

- `faollik/db.sqlite3` — baza;
- `faollik/media/` — rasmlar.

Ularni vaqti-vaqti bilan yuklab olib turing. cPanel → **Backup** bo'limi ham bor.

---

## B. VPS (Ubuntu 22.04/24.04)

```bash
sudo apt update && sudo apt install -y python3-venv nginx libreoffice-writer fonts-liberation certbot python3-certbot-nginx git
```

```bash
sudo adduser --disabled-password --gecos "" faollik
```

```bash
sudo -u faollik git clone https://github.com/ChirmashevAbdujalil/axmedovF.git /home/faollik/app
```

Agar repozitoriy yopiq bo'lsa, oldin serverga GitHub deploy kalitini qo'shing.

```bash
cd /home/faollik/app && sudo -u faollik python3 -m venv .venv && sudo -u faollik .venv/bin/pip install -r requirements.txt
```

`.env` faylini yarating: A bo'limining 4-bandidagi namunani oling, faqat `AUTO_MIGRATE=False` qoldiring.

```bash
sudo -u faollik nano /home/faollik/app/.env
```

```bash
sudo -u faollik .venv/bin/python manage.py migrate && sudo -u faollik .venv/bin/python manage.py load_initial && sudo -u faollik .venv/bin/python manage.py collectstatic --noinput
```

```bash
sudo -u faollik .venv/bin/python manage.py createsuperuser
```

```bash
sudo cp deploy/faollik.service /etc/systemd/system/ && sudo systemctl enable --now faollik
```

```bash
sudo cp deploy/nginx-faollik.conf /etc/nginx/sites-available/faollik && sudo ln -s /etc/nginx/sites-available/faollik /etc/nginx/sites-enabled/ && sudo nginx -t && sudo systemctl reload nginx
```

```bash
sudo certbot --nginx -d ijtimoiyfaollik.uz -d www.ijtimoiyfaollik.uz
```

`deploy/` fayllaridagi `ijtimoiyfaollik.uz` ni o'z domeningizga almashtiring.

Server qayta yuklansa, `systemd` saytni o'zi ishga tushiradi va bot ham u bilan birga ishlaydi.

Yangilash:

```bash
cd /home/faollik/app && sudo -u faollik git pull && sudo -u faollik .venv/bin/pip install -r requirements.txt && sudo -u faollik .venv/bin/python manage.py migrate && sudo systemctl restart faollik
```

---

## Muammolar

| Belgi | Sabab va yechim |
|---|---|
| Sayt "Bad Request (400)" beradi | `DJANGO_ALLOWED_HOSTS` da domen yo'q |
| CSRF xatosi (forma yuborilmaydi) | `DJANGO_CSRF_TRUSTED_ORIGINS` da `https://domen` yo'q |
| `ImproperlyConfigured: DJANGO_SECRET_KEY` | `.env` da `DJANGO_SECRET_KEY` yozilmagan |
| `no such table` | Baza yaratilmagan: `AUTO_MIGRATE=True` qilib **Restart** bosing yoki `python manage.py migrate` ni ishga tushiring |
| Bot javob bermaydi | **Bot holati** sahifasidagi "Oxirgi xato" qatoriga qarang. Ko'p uchraydigan sabablar: SSL yo'q yoki `SITE_URL` noto'g'ri |
| Kanal ⚠️ "admin emas" | Botni o'sha kanalga administrator qiling |
| Rasmlar ko'rinmaydi | `media/` papkasiga yozish huquqi yo'q: File Manager → Permissions → `755` |

Bot holatini terminal orqali ham tekshirish mumkin:

```bash
python manage.py setwebhook --info
```
