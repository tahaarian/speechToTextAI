# SpeechToTextAI — تبدیل گفتار به متن

وب‌اپلیکیشن فارسی‌محور و واکنش‌گرا برای تبدیل صوت به متن با معماری **FastAPI، SQLite/SQLAlchemy و JWT**. رابط کاربری برای فارسی (fa)، انگلیسی (en) و آلمانی (de) طراحی شده و از بارگذاری فایل صوتی و ضبط مستقیم میکروفون پشتیبانی می‌کند.

> وضعیت پیاده‌سازی: هسته احراز هویت، آپلود، ضبط مرورگر، تاریخچه و پاک‌سازی فایل به‌صورت production-ready پیاده شده‌اند. مسیر واقعی tinyasr به‌صورت adapter قابل‌تعریف است و تا زمانی که مدل/کتابخانهtinyasr وصل نشود، خروجی mock برگردانده می‌شود.

## امکانات

- ورود و ثبت‌نام امن با رمز hash شده و JWT Bearer token
- آپلود WAV, MP3, M4A, OGG, FLAC, WEBM و MP3/MPEG audio (حداکثر ۲۵MB)
- ضبط زنده میکروفون در مرورگر و ارسال مستقیم WebM
- انتخاب زبان fa/en/de، خروجی RTL برای فارسی
- حذف فایل موقت بلافاصله در بلوک `finally` پس از آپلود/پردازش
- تاریخچه کاری برای هر کاربر
- رابط شرکتی responsive با Tailwind-inspired custom CSS و JavaScript بدون فریمورک
- ساختار آماده مدل برای هر سه زبان و asset placeholder

## ساختار پروژه

```text
speechToTextAI/
├── backend/main.py        # API، auth، DB، upload و ASR adapter
├── backend/requirements.txt
├── frontend/templates/index.html
├── frontend/static/css/app.css
├── frontend/static/js/app.js
├── models/fa/             # tinyasr Persian model assets
├── models/en/             # tinyasr English model assets
├── models/de/             # tinyasr German model assets
├── uploads/               # temp files, ignored by git
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## اجرا محلی

پایتون 3.11+ لازم است.

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows
# .venv\Scripts\activate

pip install -r backend/requirements.txt
cp .env.example .env   # سپس APP_SECRET را عوض کنید
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

سپس `http://localhost:8000` را باز کنید. برای تست، یک کاربر ثبت‌نام کنید و فایل/ضبط صوتی ارسال کنید.

## تنظیم محیطی

| متغیر | توضیح |
|---|---|
| `APP_SECRET` | کلید JWT. در production مقدار طولانی و تصادفی بگذارید. |
| `DATABASE_URL` | پیش‌فرض SQLite؛ برای PostgreSQL می‌توان URL داد. |
| `ENVIRONMENT` | مقدار `production` را فقط با APP_SECRET تنظیم‌شده استفاده کنید. |

## اتصال tinyasr واقعی

در `backend/main.py` تابع `mock_or_tinyasr` را با استنتاج واقعی tinyasr جایگزین کنید. مسیر مدل‌ها در `MODELS_DIR` تعریف شده و زیرپوشه‌های `fa`, `en`, `de` هستند. هر مدل را طبق مستندات مخزن dkaraush/tinyasr در پوشه زبان مربوطه قرار دهید؛ فایل‌های بزرگ را در Git نگه ندارید و با Git LFS یا object storage مدیریت کنید.

از آنجا که tinyasr و مدل‌ها وابستگی خارجی دارند، فایل‌های مدل در این پروژه به‌صورت placeholder هستند و asset واقعی باید از منبع رسمی tinyasr دریافت شود.

## استقرار

برای سرور واقعی از reverse proxy (Nginx/Caddy) با HTTPS استفاده کنید؛ میکروفون فقط روی localhost یا HTTPS فعال است. `APP_SECRET` را تغییر دهید، DB را در صورت نیاز به PostgreSQL منتقل کنید و static files را از proxy سرو کنید.

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

## نکته امنیتی

فایل صوتی آپلودشده در پوشه temp ساخته و در `finally` پاک می‌شود؛ حتی اگر پردازش خطا بدهد. متن استخراج‌شده و نام فایل در DB نگه‌داری می‌شود. قبل از استفاده عمومی، rate limiting، backups، object storage و policy retention را مطابق نیاز خود تنظیم کنید.

## لایسنس

MIT — جزئیات در `LICENSE`.
