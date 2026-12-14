from __future__ import annotations

import asyncio, csv, ctypes, hashlib, io, json, logging, os, re, sqlite3, sys, threading, webbrowser, zipfile, uuid
from ctypes import wintypes
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse, StreamingResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PhoneCodeExpiredError, FloodWaitError
from telethon.tl.types import Channel, ChatInviteAlready, PeerChannel
from telethon.tl.functions.messages import CheckChatInviteRequest

APP_VERSION = "7.13.0"
if getattr(sys, "frozen", False):
    RESOURCE_DIR = Path(sys._MEIPASS)
    USER_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path(sys.executable).parent))) / "OtaghRasadTabyeen"
else:
    RESOURCE_DIR = Path(__file__).resolve().parent
    USER_DIR = RESOURCE_DIR / "data"

STATIC_DIR = RESOURCE_DIR / "static"
INDEX_FILE = RESOURCE_DIR / "index.html"
MEDIA_DIR = USER_DIR / "media"
BANK_DIR = USER_DIR / "banks"
DB_FILE = USER_DIR / "rasad.db"
SESSION_FILE = USER_DIR / "telegram_user"
CONFIG_FILE = USER_DIR / "telegram_config.dpapi"
POLL_SECONDS = 120
MAX_MEDIA_BYTES = 50 * 1024 * 1024
MAX_MEDIA_FILES_PER_CHANNEL = 10
MAX_CHANNELS = 150
MAX_BANK_BYTES = 8 * 1024 * 1024 * 1024

DEFAULT_NEWS_CHANNELS = [
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری تسنیم", "TasnimNews"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری فارس", "Farsna"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری ایسنا", "isna94"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری مهر", "Mehrnews"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "باشگاه خبرنگاران جوان", "yjcnewschannel"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری ایرنا", "IRNA_1313"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "شبکه خبر", "iribnews"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری برنا", "Bornanews_ir"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری ایلنا", "ilnair"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خبرگزاری میزان", "mizanplus"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "خانه ملت", "Icana"),
    ("خبرگزاری‌ها و رسانه‌های رسمی ایران", "مشرق نیوز", "mashreghnews_channel"),

    ("رسانه‌های فارسی‌زبان خارج از ایران", "بی‌بی‌سی فارسی", "BBCPersian"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "ایران اینترنشنال", "IranintlTV"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "صدای آمریکا", "VOAfarsi"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "رادیو فردا", "RadioFarda"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "دویچه‌وله فارسی", "dw_farsi"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "یورونیوز فارسی", "euronewspe"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "منوتو", "ManotoTV"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "العربیه فارسی", "AlArabiya_far"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "الجزیره فارسی", "AjaNews_persian"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "آنادولو فارسی", "aa_persian"),
    ("رسانه‌های فارسی‌زبان خارج از ایران", "میدل‌ایست نیوز", "mdeastnews"),

    ("کانال‌های خبری مستقل و پرمخاطب", "وحید آنلاین", "VahidOnline"),
    ("کانال‌های خبری مستقل و پرمخاطب", "خبرفوری", "akhbarefori"),
    ("کانال‌های خبری مستقل و پرمخاطب", "آخرین خبر", "akharinkhabar"),
    ("کانال‌های خبری مستقل و پرمخاطب", "خبر ویژه", "Khabare_vije"),
    ("کانال‌های خبری مستقل و پرمخاطب", "اخبار منتخب", "akhbar_montakhab"),
    ("کانال‌های خبری مستقل و پرمخاطب", "خبرهای فوری مهم", "Khabar_Fouri"),
    ("کانال‌های خبری مستقل و پرمخاطب", "تابناک", "TeleTabnak"),
    ("کانال‌های خبری مستقل و پرمخاطب", "فرارو", "fararunews"),
    ("کانال‌های خبری مستقل و پرمخاطب", "انتخاب", "Entekhab_ir"),
    ("کانال‌های خبری مستقل و پرمخاطب", "دیده‌بان ایران", "didebaniran"),
    ("کانال‌های خبری مستقل و پرمخاطب", "رویداد۲۴", "rouydad24"),
    ("کانال‌های خبری مستقل و پرمخاطب", "انصاف نیوز", "ensafnews"),
    ("کانال‌های خبری مستقل و پرمخاطب", "خبرآنلاین", "khabaronline"),
    ("کانال‌های خبری مستقل و پرمخاطب", "پارسینه", "parsine"),
    ("کانال‌های خبری مستقل و پرمخاطب", "صرفاً جهت اطلاع", "serfan_jahate_ettela"),
    ("کانال‌های خبری مستقل و پرمخاطب", "رجا نیوز", "rajanews_com"),

    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "صابرین نیوز", "Saberin_ir"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "بیسیمچی مدیا", "bisimchimedia"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "فارس بین‌الملل", "FarsNewsInt"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "جهان تسنیم", "JahanTasnim"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "جهان ایرنا", "jahan_irna"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "سهام نیوز", "sahamnewsorg"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "رصد", "rasadkhabar"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "اصلاحات نیوز", "Eslahatnews"),
    ("کانال‌های سیاسی، امنیتی و منطقه‌ای", "بلومبرگ فارسی", "persiannbloomberg"),

    ("کانال‌های اقتصادی و بازار", "اقتصاد آنلاین", "eghtesadonline"),
    ("کانال‌های اقتصادی و بازار", "اقتصادنیوز", "Eghtesadnews_com"),
    ("کانال‌های اقتصادی و بازار", "دنیای اقتصاد", "den_ir"),
    ("کانال‌های اقتصادی و بازار", "تجارت‌نیوز", "tejaratnews"),
    ("کانال‌های اقتصادی و بازار", "شانا", "shananewsroom"),
]

api_id: int | None = None
api_hash: str | None = None
phone_number: str | None = None
client: TelegramClient | None = None
pending_code_hash: str | None = None
monitoring = False
monitor_task: asyncio.Task | None = None
last_poll: str | None = None
poll_lock = asyncio.Lock()
search_lock = asyncio.Lock()
current_search: list[dict] = []
search_meta: dict = {}
bank_directories: dict[str, Path] = {}

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

def now_iso() -> str:
    return utc_now().isoformat()

def db():
    con = sqlite3.connect(DB_FILE, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def dpapi_transform(payload: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        prefix = b"DEV-PLAINTEXT\\0"
        return prefix + payload if protect else payload.removeprefix(prefix)
    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]
    raw = ctypes.create_string_buffer(payload)
    source = DATA_BLOB(len(payload), ctypes.cast(raw, ctypes.POINTER(ctypes.c_ubyte)))
    target = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    if protect:
        ok = crypt32.CryptProtectData(ctypes.byref(source), ctypes.c_wchar_p("Otagh Rasad Tabyeen"), None, None, None, 0, ctypes.byref(target))
    else:
        ok = crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target))
    if not ok:
        raise OSError("Windows DPAPI could not encrypt/decrypt local credentials")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(target.pbData)

def save_config() -> None:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    raw = json.dumps({"api_id": api_id, "api_hash": api_hash, "phone": phone_number}, ensure_ascii=False).encode("utf-8")
    CONFIG_FILE.write_bytes(dpapi_transform(raw, True))

def load_config() -> None:
    global api_id, api_hash, phone_number
    if not CONFIG_FILE.exists():
        return
    try:
        data = json.loads(dpapi_transform(CONFIG_FILE.read_bytes(), False).decode("utf-8"))
        api_id, api_hash, phone_number = int(data["api_id"]), str(data["api_hash"]), str(data["phone"])
    except Exception:
        logging.exception("Could not read encrypted configuration")

def initialize_database() -> None:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    load_config()
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS channels(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL, title TEXT, entity_id TEXT,
            last_message_id INTEGER NOT NULL DEFAULT 0,
            accessible INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'ثبت‌شده',
            created_at TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'سایر منابع')""")
        channel_columns = {row["name"] for row in con.execute("PRAGMA table_info(channels)")}
        if "category" not in channel_columns:
            con.execute("ALTER TABLE channels ADD COLUMN category TEXT NOT NULL DEFAULT 'سایر منابع'")
        con.execute("""CREATE TABLE IF NOT EXISTS app_meta(
            key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
        seeded = con.execute(
            "SELECT value FROM app_meta WHERE key='default_news_channels_v1'"
        ).fetchone()
        if not seeded:
            present = int(con.execute("SELECT COUNT(*) FROM channels").fetchone()[0])
            room = max(0, MAX_CHANNELS - present)
            inserted = 0
            for category, title, username in DEFAULT_NEWS_CHANNELS:
                existing = con.execute(
                    "SELECT id,category FROM channels WHERE lower(username)=lower(?)",
                    (username,)
                ).fetchone()
                if existing:
                    if not existing["category"] or existing["category"] == "سایر منابع":
                        con.execute("UPDATE channels SET category=? WHERE id=?", (category, existing["id"]))
                    continue
                if inserted >= room:
                    continue
                con.execute(
                    """INSERT INTO channels(username,title,entity_id,accessible,status,created_at,category)
                       VALUES(?,?,NULL,0,?,?,?)""",
                    (username, title, "ثبت در فهرست؛ دسترسی هنگام جست‌وجو بررسی می‌شود", now_iso(), category)
                )
                inserted += 1
            con.execute(
                "INSERT OR REPLACE INTO app_meta(key,value) VALUES('default_news_channels_v1',?)",
                (json.dumps({"inserted": inserted, "catalogue_total": len(DEFAULT_NEWS_CHANNELS)}, ensure_ascii=False),)
            )
        con.execute("""CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
            message_id INTEGER NOT NULL, channel_username TEXT NOT NULL,
            channel_title TEXT, text TEXT, published_at TEXT NOT NULL,
            link TEXT NOT NULL, media_type TEXT, media_path TEXT,
            UNIQUE(channel_id,message_id))""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_posts_published ON posts(published_at)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_posts_channel ON posts(channel_id)")
    con.close()

def normalize_text(value: str) -> str:
    value = (value or "").replace("\u200c", " ").replace("\u200f", " ").replace("\u200e", " ")
    value = value.translate(str.maketrans({"ي":"ی","ك":"ک","ۀ":"ه","ة":"ه","ؤ":"و","إ":"ا","أ":"ا","آ":"ا"}))
    value = re.sub(r"[\u064b-\u065f\u0670]", "", value)
    return " ".join(value.lower().split())


def clean_message_text(value: str) -> str:
    """Preserve Telegram paragraph/headline boundaries for event extraction."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in (value or "").splitlines() if line.strip()]
    return "\n".join(lines)

WORD_ALIASES = {
    "مذاکرات":"مذاکره", "اعتراضات":"اعتراض", "انتخابات":"انتخاب",
    "تحریمات":"تحریم", "گفتگوها":"گفتگو", "گفت‌وگوها":"گفتگو"
}

STOP_WORDS = {
    "برای","اینکه","است","بود","شد","کرد","دارد","هست","اما","اگر","همین","روی","بعد","قبل",
    "باید","شود","خواهد","اعلام","گفت","گفته","کرده","از","به","در","با","که","را",
    "و","یا","تا","یک","آن","این","های","هایی","شود","کردند","کرده‌اند","می‌کند","می‌شوند",
    "خبر","گزارش","تصویر","ویدیو","امروز","دیروز","شبکه","کانال","منابع","گفتگو","گفت‌وگو",
    "شدند","مورد","همچنین","براساس","ضمن","اظهار","درباره","درمورد","نیز","علیه","وی","آنان","آنها",
    "تازه","جدید","منتشر","شدند","شدن","خواهد","می‌شود","می‌شوند"
}

ACTOR_ALIASES = {
    "ایران": ["ایران","ایرانی","تهران","جمهوری اسلامی"],
    "آمریکا": ["آمریکا","امریکا","آمریکایی","امریکایی","ایالات متحده","واشنگتن","کاخ سفید","دولت آمریکا","دولت امریکا"],
    "اسرائیل": ["اسرائیل","اسراییل","اسرائیلی","اسراییلی","تل‌آویو","تل اویو","رژیم صهیونیستی"],
    "روسیه": ["روسیه","مسکو","کرملین"],
    "چین": ["چین","پکن"],
    "عراق": ["عراق","بغداد"],
    "ترکیه": ["ترکیه","آنکارا"],
    "عربستان": ["عربستان","ریاض","سعودی"],
    "قطر": ["قطر","دوحه"],
    "امارات": ["امارات","ابوظبی"],
    "لبنان": ["لبنان","بیروت"],
    "سوریه": ["سوریه","دمشق"],
    "اوکراین": ["اوکراین","کی‌یف","کیف"],
    "بریتانیا": ["بریتانیا","انگلیس","لندن"],
    "فرانسه": ["فرانسه","پاریس"],
    "آلمان": ["آلمان","برلین"],
    "سازمان ملل": ["سازمان ملل","ملل متحد"],
    "اتحادیه اروپا": ["اتحادیه اروپا","بروکسل"],
    "ناتو": ["ناتو"],
    "حماس": ["حماس"],
    "حزب‌الله": ["حزب الله","حزب‌الله"],
    "حوثی‌ها": ["حوثی","انصارالله","انصار الله"],
    "سپاه پاسداران": ["سپاه پاسداران","سپاه"],
    "ارتش اسرائیل": ["ارتش اسرائیل","ارتش اسراییل","ارتش دفاعی اسرائیل"]
}

EVENT_ACTIONS = {
    "کمک": ["کمک بشردوستانه","کمک های بشردوستانه","کمک انسانی","امداد بشردوستانه","امداد انسانی","کمک مالی","کمک تسلیحاتی"],
    "رد_پیشنهاد": ["رد کرد","رد شد","نپذیرفت","نپذیرند","نمی‌پذیرد","نمی پذیرد","مخالفت کرد","پیشنهاد را رد"],
    "پیشنهاد": ["پیشنهاد داد","پیشنهاد کرد","پیشنهاد","ارائه کرد","اعلام آمادگی","آمادگی برای"],
    "مذاکره": ["مذاکره","مذاکرات","گفتگو","گفت‌وگو","مذاکره کرد","رایزنی"],
    "حمله": ["حمله","بمباران","موشک‌باران","موشک باران","حمله پهپادی","یورش"],
    "تحریم": ["تحریم","تحریم‌ها","تحریم های","محدودیت اقتصادی"],
    "توافق": ["توافق","توافق‌نامه","توافقنامه","تفاهم","امضای توافق"],
    "دیدار": ["دیدار","ملاقات","سفر","نشست"],
    "تهدید": ["تهدید","هشدار داد","اولتیماتوم"],
    "حمایت": ["حمایت کرد","حمایت از","پشتیبانی کرد"],
    "محکومیت": ["محکوم کرد","محکومیت","محکوم کردن"],
    "بازداشت": ["بازداشت","دستگیر کرد","دستگیری"],
    "آتش‌بس": ["آتش‌بس","آتش بس","توقف درگیری","وقفه جنگی"],
    "انتقال": ["انتقال داد","منتقل کرد","ارسال کرد","فرستاد"],
    "استعفا": ["استعفا","کناره‌گیری","کناره گیری"],
    "افزایش": ["افزایش یافت","افزایش داد","بالا رفت"],
    "کاهش": ["کاهش یافت","کاهش داد","پایین آمد"],
    "انتخابات": ["انتخابات","رای‌گیری","رای گیری","انتخاب شد"]
}

EVENT_OBJECTS = {
    "کمک_بشردوستانه": ["کمک بشردوستانه","کمک های بشردوستانه","کمک انسانی","امداد بشردوستانه","امداد انسانی"],
    "کمک_مالی": ["کمک مالی","حمایت مالی"],
    "کمک_تسلیحاتی": ["کمک تسلیحاتی","کمک نظامی","تسلیحات"],
    "مذاکرات": ["مذاکره","مذاکرات","گفتگو","گفت‌وگو","رایزنی"],
    "تحریم": ["تحریم","تحریم‌ها","تحریم های"],
    "برنامه_هسته‌ای": ["برنامه هسته‌ای","پرونده هسته‌ای","غنی‌سازی","غنی سازی"],
    "نفت": ["نفت","صادرات نفت","بازار نفت"],
    "گاز": ["گاز","صادرات گاز","میدان گازی"],
    "موشک": ["موشک","موشکی","موشک‌های"],
    "حمله_نظامی": ["حمله نظامی","عملیات نظامی","بمباران"],
    "آتش‌بس": ["آتش‌بس","آتش بس","توقف درگیری"],
    "انتخابات": ["انتخابات","رای‌گیری","رای گیری"],
    "مهاجرت": ["مهاجرت","پناهجویان","پناهندگان"],
    "مرز": ["مرز","مرزی","گذرگاه مرزی"],
    "نرخ_ارز": ["نرخ ارز","قیمت دلار","بازار ارز"],
    "تورم": ["تورم","گرانی","شاخص قیمت"],
    "نظامی": ["نیروهای نظامی","نیروی نظامی","ارتش","سپاه"]
}

RELATION_CUES = {
    "denial": ["تکذیب","تکذیب کرد","صحت ندارد","نادرست است","جعلی","شایعه است","رد این خبر"],
    "analysis": ["تحلیل","بررسی","ارزیابی","یادداشت","تحلیل می‌کند","تحلیل کرد","تحلیلگر"],
    "reaction": ["واکنش","استقبال","انتقاد","محکوم","ابراز نگرانی","هشدار","موضع‌گیری","موضع گیری","حمایت از"],
    "impact": ["پیامد","تبعات","تاثیر","تأثیر","اثر","نتیجه","پیامدهای"]
}

RELATION_LABELS = {
    "direct": "گزارش مستقیم",
    "reaction": "واکنش",
    "analysis": "تحلیل رسانه‌ای",
    "denial": "تکذیب",
    "impact": "پیامد",
    "related": "خبر تکمیلی"
}

def tokenize(text: str) -> set[str]:
    value = normalize_text(text)
    words = re.findall(r"[\w\u0600-\u06FF]{3,}", value)
    result = set()
    for word in words:
        if word in WORD_ALIASES:
            word = WORD_ALIASES[word]
        if word in STOP_WORDS:
            continue
        for suffix in ("هایی", "های", "ترین", "شان", "مان", "تان", "ها", "تر"):
            if len(word) > len(suffix) + 3 and word.endswith(suffix):
                word = word[:-len(suffix)]
                break
        if word not in STOP_WORDS and len(word) >= 3:
            result.add(word)
    return result

def parse_keywords(value: str) -> list[str]:
    parts = re.split(r"[,،;؛\n\r]+", value or "")
    found, seen = [], set()
    for part in parts:
        term = normalize_text(part).strip()
        if len(term) < 2 or term in seen:
            continue
        seen.add(term)
        found.append(term)
    return found

def message_matches_keywords(text: str, keywords: list[str], match_mode: str = "any") -> bool:
    if not keywords:
        return False
    normalized = normalize_text(text)
    tokens = tokenize(normalized)
    def matches(term: str) -> bool:
        term = normalize_text(term).strip()
        term = WORD_ALIASES.get(term, term)
        if " " in term:
            return term in normalized
        if term in tokens:
            return True
        return bool(re.search(r"(?<![\w\u0600-\u06FF])" + re.escape(term) +
                              r"(?![\w\u0600-\u06FF])", normalized))
    results = [matches(term) for term in keywords]
    return all(results) if match_mode == "all" else any(results)

def similarity(a: str, b: str) -> float:
    x, y = tokenize(a), tokenize(b)
    if not x or not y:
        return 0.0
    shared = x & y
    if len(shared) < 2:
        return 0.0
    union = len(x | y)
    containment = len(shared) / max(1, min(len(x), len(y)))
    jaccard = len(shared) / max(1, union)
    return 0.45 * jaccard + 0.55 * containment

# واژگان رویداد به‌جای شباهت عمومی واژه‌ها به کار می‌روند.
# این فهرست عمداً محافظه‌کارانه است: مکان یا بازیگر به‌تنهایی شناسه رویداد نیست.
EVENT_ANCHORS = {
    "humanitarian_aid": [
        "کمک بشردوستانه", "کمک های بشردوستانه", "کمک انسانی",
        "اقلام بشردوستانه", "کالاهای بشردوستانه", "کمک های دارویی",
        "کمک دارویی", "محموله دارویی", "محموله های دارویی",
        "ارسال دارو", "ارسال دارو به ایران"
    ],
    "uav_radio_center": [
        "مرکز ارتباطات هدایت رادیویی", "مرکز ارتباطات و هدایت رادیویی",
        "مرکز هدایت رادیویی", "هدایت رادیویی پهپاد",
        "مرکز ارتباطات پهپادهای"
    ],
    "al_salem_base": ["علی السالم", "پایگاه علی السالم", "پایگاه علی‌السالم"],
    "sea_mine_incident": [
        "مین دریایی", "مین های دریایی", "برخورد با مین",
        "برخورد نفتکش با مین", "انفجار مین دریایی"
    ],
    "oil_tanker": ["نفتکش", "نفت کش", "نفتکش ها", "کشتی نفتکش", "کشتی های نفتکش"],
    "mq9_drone": ["mq-9", "mq9", "ام کیو ۹", "ام کیو 9", "ام کیو۹"],
    "mq1_drone": ["mq-1", "mq1", "ام کیو ۱", "ام کیو1"],
    "mqm170_drone": ["mqm-170", "mqm170", "ام کیو ام ۱۷۰"],
    "insulin_shortage": ["کمبود انسولین", "انسولین"],
    "dimon_nuclear_site": ["دیمونا", "تاسیسات هسته ای دیمونا", "تأسیسات هسته ای دیمونا"],
    "iran_us_nuclear_negotiations": [
        "مذاکرات هسته ای ایران و آمریکا", "مذاکرات ایران و آمریکا درباره توافق هسته ای",
        "مذاکره ایران و آمریکا درباره برنامه هسته ای", "توافق هسته ای ایران و آمریکا"
    ],
    "s400_f35": ["اس ۴۰۰", "اس 400", "s-400", "s400", "اف ۳۵", "f-35", "f35"],
    "remigration_plan": ["بازمهاجرت", "باز مهاجرت", "مهاجرت معکوس"],
    "minister_impeachment": ["استیضاح وزیر تعاون", "استیضاح وزیر کار", "احمد میدری"],
    "political_prisoner_health": ["مرخصی درمانی", "درمان زندانی", "وضعیت جسمی زندانی"],
    "death_sentences": ["حکم اعدام", "احکام اعدام", "دیوان عالی کشور"],
    "snowfall": ["بارش برف", "برف سنگین", "بارش برف سنگین"]
}

EVENT_ACTION_PHRASES = {
    "attack": ["حمله", "هدف قرار داد", "هدف قرار داده", "مورد اصابت قرار گرفت",
               "درهم کوبید", "منهدم کرد", "سرنگون کرد", "انهدام", "بمباران"],
    "proposal": ["پیشنهاد", "مطرح کرد", "ارائه کرد", "پیشنهاد داد", "اعلام آمادگی"],
    "rejection": ["رد کرد", "رد شد", "نپذیرفت", "نپذیرفته", "مخالفت کرد"],
    "denial": ["تکذیب", "نادرست است", "صحت ندارد", "دروغ خواند", "رد این خبر"],
    "negotiation": ["مذاکره", "مذاکرات", "رایزنی", "گفتگو", "گفت و گو"],
    "interception": ["رهگیری", "مقابله با حملات", "سرنگون", "مورد اصابت"],
    "explosion": ["انفجار", "منفجر شد", "آتش گرفت", "آتش سوزی"],
    "arrest": ["بازداشت", "دستگیر شد", "دستگیری"],
    "election": ["انتخابات", "انتخاباتی", "رای گیری"],
    "impeachment": ["استیضاح", "رای مخالف", "برکناری وزیر"],
    "warning": ["هشدار داد", "هشدار داده", "تهدید کرد"],
    "shortage": ["کمبود", "کمیاب شده", "در دسترس نیست"]
}

LOCATION_ALIASES = {
    "کویت": ["کویت"],
    "شمال کشور": ["شمال کشور"],
    "تنگه هرمز": ["تنگه هرمز", "هرمز"],
    "جزیره هنگام": ["جزیره هنگام", "هنگام"],
    "قشم": ["قشم", "جزیره قشم"],
    "سوریه": ["سوریه", "دمشق"],
    "ترکیه": ["ترکیه", "آنکارا"],
    "اسپانیا": ["اسپانیا"],
    "اسرائیل": ["اسرائیل", "اسراییل", "تل آویو"],
    "بریتانیا": ["بریتانیا", "انگلیس", "بریتانیا"],
    "دیمونا": ["دیمونا"]
}

PROFILE_GENERIC_TERMS = {
    "مقام", "مقامات", "مسئول", "مسئولان", "سخنگو", "رئیس", "رییس",
    "خبرنگار", "گزارشگر", "پژوهشگر", "کارشناس", "گفتگو", "تحلیل",
    "تحلیلگر", "واکنش", "خبر", "گزارش", "رسانه", "کانال", "امروز",
    "دیروز", "دوشنبه", "شنبه", "یکشنبه", "تازه", "جدید", "مطرح",
    "اعلام", "اعلامیه", "اطلاعیه", "بر اساس", "براساس", "کشور",
    "کشورهای", "منطقه", "جهان", "دولت", "جمهوری", "اسلامی",
    "آمریکایی", "ایرانی", "اسرائیلی", "اسراییلی", "گفت", "گفته",
    "افزود", "نوشت", "منتشر", "کرد", "شد", "است", "بود"
}

def _phrase_hits(text: str, phrases: list[str]) -> set[str]:
    normalized = normalize_text(text)
    found = set()
    for phrase in phrases:
        p = normalize_text(phrase)
        if not p:
            continue
        pattern = r"(?<![\w])" + re.escape(p).replace(r"\ ", r"\s+") + r"(?![\w])"
        if re.search(pattern, normalized):
            found.add(p)
    return found

def _lead_text(text: str, max_chars: int = 700) -> str:
    """Use the headline/first sentence as the post's main event.
    Later sentences may mention other news and must not create cross-topic matches."""
    raw = re.sub(r"https?://\S+", " ", (text or ""))
    raw = re.sub(r"@\w+", " ", raw)
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw.splitlines() if line.strip()]
    if not lines:
        return ""

    def first_sentence(value: str) -> str:
        parts = re.split(r"(?<=[.!?؟])\s+", value.strip())
        return parts[0].strip() if parts else value.strip()

    if len(lines) > 1:
        lead = lines[0]
        if len(lead) < 140:
            lead += " " + first_sentence(lines[1])
    else:
        # In a single-paragraph post, retain only the lead sentence. Adding
        # sentence two caused secondary mentions to contaminate event dossiers.
        lead = first_sentence(lines[0])
    return lead[:max_chars].strip()

def classify_relation(text: str) -> str:
    normalized = normalize_text(_lead_text(text, 520))
    for relation in ("denial", "analysis", "reaction", "impact"):
        if _phrase_hits(normalized, RELATION_CUES[relation]):
            return relation
    return "direct"

def _extract_actors(text: str) -> set[str]:
    entities = set()
    for actor, aliases in ACTOR_ALIASES.items():
        if _phrase_hits(text, aliases):
            entities.add(actor)
    return entities

def _extract_recipients(text: str) -> set[str]:
    normalized = normalize_text(text)
    recipients = set()
    for actor, aliases in ACTOR_ALIASES.items():
        for alias in aliases:
            phrase = normalize_text(alias)
            if not phrase:
                continue
            pattern = r"(?:به|برای|به مقصد|در اختیار)\s+" + re.escape(phrase) + r"(?![\w])"
            if re.search(pattern, normalized):
                recipients.add(actor)
                break
    return recipients

def extract_event_profile(text: str) -> dict:
    lead = _lead_text(text)
    normalized = normalize_text(lead)
    entities = _extract_actors(normalized)
    recipients = _extract_recipients(normalized)

    actions = set()
    action_terms = set()
    for action, phrases in EVENT_ACTION_PHRASES.items():
        hits = _phrase_hits(normalized, phrases)
        if hits:
            actions.add(action)
            for hit in hits:
                action_terms.update(tokenize(hit))

    event_anchors = set()
    anchor_terms = set()
    for anchor, phrases in EVENT_ANCHORS.items():
        hits = _phrase_hits(normalized, phrases)
        if hits:
            event_anchors.add(anchor)
            for hit in hits:
                anchor_terms.update(tokenize(hit))

    locations = set()
    for place, aliases in LOCATION_ALIASES.items():
        if _phrase_hits(normalized, aliases):
            locations.add(place)

    actor_terms = set()
    for actor in entities:
        actor_terms.update(tokenize(actor))
        actor_terms.update(tokenize(" ".join(ACTOR_ALIASES.get(actor, []))))

    location_terms = set()
    for place in locations:
        location_terms.update(tokenize(place))
        location_terms.update(tokenize(" ".join(LOCATION_ALIASES.get(place, []))))

    focus = tokenize(normalized) - actor_terms - action_terms - anchor_terms - location_terms
    focus = {word for word in focus if len(word) >= 4 and word not in PROFILE_GENERIC_TERMS}

    return {
        "entities": entities,
        "recipients": recipients,
        "actions": actions,
        "event_anchors": event_anchors,
        "locations": locations,
        "focus": focus,
        "relation": classify_relation(lead),
        "length": len(normalized),
        "lead": lead
    }

def _profile_richness(profile: dict) -> int:
    return (
        12 * len(profile["event_anchors"]) +
        7 * len(profile["recipients"]) +
        5 * len(profile["entities"]) +
        4 * len(profile["actions"]) +
        min(8, len(profile["focus"]))
    )

def _profile_index_terms(profile: dict) -> set[str]:
    terms = set(profile["event_anchors"]) | set(profile["entities"]) | set(profile["actions"])
    terms.update(profile.get("recipients", set()))
    terms.update(profile.get("locations", set()))
    terms.update(sorted(profile["focus"], key=lambda x: (-len(x), x))[:12])
    return terms

def event_pair_score(left: dict, right: dict) -> float:
    """Conservative event-level match. Shared country names or generic words
    are never enough; explicit event anchors and compatible roles are required."""
    shared_anchors = left["event_anchors"] & right["event_anchors"]
    shared_entities = left["entities"] & right["entities"]
    shared_recipients = left.get("recipients", set()) & right.get("recipients", set())
    shared_actions = left["actions"] & right["actions"]
    shared_focus = left["focus"] & right["focus"]
    shared_locations = left.get("locations", set()) & right.get("locations", set())
    followup = left["relation"] != "direct" or right["relation"] != "direct"

    if left.get("recipients") and right.get("recipients") and not shared_recipients:
        return 0.0
    if left["entities"] and right["entities"] and not shared_entities:
        if not (shared_anchors and followup and shared_locations):
            return 0.0
    if left.get("locations") and right.get("locations") and not shared_locations:
        # Distinct named locations are a strong contradiction for one incident.
        return 0.0

    if shared_anchors:
        # Two different specific event anchors may coexist in one story, but
        # at least one must match exactly. A shared location alone is not enough.
        if left["actions"] and right["actions"] and not shared_actions and not followup:
            return 0.0
        score = 10.0 * len(shared_anchors)
        score += 2.5 * len(shared_entities)
        score += 2.0 * len(shared_actions)
        score += 2.0 * len(shared_recipients)
        score += min(2.0, 0.5 * len(shared_focus))
        if not shared_entities and not shared_locations and not shared_recipients:
            return 0.0
        return score

    # Fallback for events without a curated anchor: require the same actors,
    # same action, and at least two distinctive terms from the lead.
    if left.get("event_anchors") or right.get("event_anchors"):
        return 0.0
    if not shared_entities or not shared_actions or len(shared_focus) < 2:
        return 0.0
    if left.get("recipients") and right.get("recipients") and not shared_recipients:
        return 0.0
    return 3.0 * len(shared_entities) + 3.0 * len(shared_actions) + min(3.0, len(shared_focus))

def matches_event_query(text: str, query_profile: dict) -> bool:
    candidate = extract_event_profile(text)
    if query_profile.get("event_anchors"):
        return event_pair_score(query_profile, candidate) >= 10.0
    # When a query has no known event anchor, fall back only to a strong
    # actor-action-focus match; a bag of shared words is deliberately rejected.
    return event_pair_score(query_profile, candidate) >= 8.0

def matches_manual_query(text: str, query_text: str, query_profile: dict | None = None) -> bool:
    """Search literal terms as well as event-aware related coverage."""
    query = normalize_text(query_text)
    candidate = normalize_text(text)
    if not query or not candidate:
        return False

    # An exact phrase is always a valid manual-search hit.
    if query in candidate:
        return True

    # Comma/semicolon/newline-separated terms are explicit alternatives.
    clauses = parse_keywords(query_text)
    if len(clauses) > 1:
        return message_matches_keywords(text, clauses, "any")

    candidate_profile = extract_event_profile(text)
    if query_profile and matches_event_query(text, query_profile):
        return True

    query_terms = tokenize(query)
    candidate_terms = tokenize(candidate)

    # Single words work like ordinary keyword searches.
    if len(query_terms) == 1:
        return next(iter(query_terms)) in candidate_terms

    if not query_terms:
        # Keep very short terms searchable even when tokenization filters them.
        short_terms = re.findall(r"[\w\u0600-\u06FF]+", query)
        return any(
            re.search(r"(?<![\w\u0600-\u06FF])" + re.escape(term) +
                      r"(?![\w\u0600-\u06FF])", candidate)
            for term in short_terms
        )

    # Do not let loose word overlap override a clear event contradiction.
    if query_profile:
        q_anchors = query_profile.get("event_anchors", set())
        c_anchors = candidate_profile.get("event_anchors", set())
        if q_anchors and c_anchors and not (q_anchors & c_anchors):
            return False
        q_recipients = query_profile.get("recipients", set())
        c_recipients = candidate_profile.get("recipients", set())
        if q_recipients and c_recipients and not (q_recipients & c_recipients):
            return False
        q_entities = query_profile.get("entities", set())
        c_entities = candidate_profile.get("entities", set())
        if q_entities and c_entities and not (q_entities & c_entities):
            return False

    shared = query_terms & candidate_terms
    # Longer descriptions need more than one incidental shared word.
    required = max(2, (len(query_terms) * 35 + 99) // 100)
    return len(shared) >= required and (len(shared) / len(query_terms)) >= 0.35


def profile_for_row(row: dict) -> dict:
    cached = row.get("_event_profile")
    if cached:
        return cached
    return extract_event_profile(row.get("text") or "")


def editorial_summary(rows: list[dict]) -> str:
    """Create a cautious, extractive editorial digest from the supplied story rows.

    This is a presentation helper only. It never searches for or adds messages;
    callers pass the exact rows already assigned to one topic/source.
    """
    def chronology_key(row: dict):
        value = str(row.get("published_at") or "")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return (0, parsed.timestamp())
        except (TypeError, ValueError, OverflowError):
            return (1, value)

    candidates: list[str] = []
    normalized_seen: set[str] = set()
    for row in sorted(rows, key=chronology_key):
        raw = str(row.get("text") or "").strip()
        if not raw:
            continue
        parts = re.split(r"(?<=[.!؟?])\s+|[\r\n]+", raw)
        sentence = next(
            (
                part.strip(" •▪️🔹-*—–\t")
                for part in parts
                if len(part.strip(" •▪️🔹-*—–\t")) >= 38
                and len(tokenize(part.strip())) >= 6
            ),
            ""
        )
        if not sentence and len(raw) >= 55 and len(tokenize(raw)) >= 7:
            sentence = raw
        if not sentence:
            continue
        if len(sentence) > 440:
            cut = sentence.rfind(" ", 0, 420)
            sentence = sentence[:cut if cut > 280 else 420].rstrip(" ،؛:") + "…"
        normalized = normalize_text(sentence)
        if not normalized or normalized in normalized_seen:
            continue
        if any(similarity(sentence, previous) >= 0.88 for previous in candidates[-24:]):
            continue
        normalized_seen.add(normalized)
        candidates.append(sentence)

    if not candidates:
        return "از پیام‌های این پرونده، جمله‌ای روشن و به‌اندازه کافی کامل برای تهیه خلاصه تحریری به دست نیامد."
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) == 2:
        return "در گزارش‌های آغازین، " + candidates[0] + " در تازه‌ترین پیام‌های بازه، " + candidates[-1]
    middle_index = len(candidates) // 2
    selected = [candidates[0], candidates[middle_index], candidates[-1]]
    if len({normalize_text(item) for item in selected}) < len(selected):
        selected = [candidates[0], candidates[-1]]
    return (
        "در آغاز بازه، " + selected[0] +
        " در ادامه، " + selected[1] +
        " و در تازه‌ترین پیام‌های بازه، " + selected[-1]
    )


def media_url_for(row: dict) -> str | None:
    name = row.get("media_path")
    if not name:
        return None
    bank_id = row.get("bank_id")
    if bank_id:
        return "/bank-media/" + str(bank_id) + "/" + quote(Path(name).name)
    return "/media/" + quote(Path(name).name)

def build_topics(rows: list[dict], min_channels: int = 2, include_all_messages: bool = False) -> list[dict]:
    # هسته هر پرونده ثابت است: پیام‌های بعدی نمی‌توانند با افزودن واژه‌های تازه،
    # تعریف رویداد را تغییر دهند یا دو پرونده مستقل را به هم زنجیر کنند.
    profiles = [(row, profile_for_row(row)) for row in rows]
    profiles = [
        pair for pair in profiles
        if pair[1]["event_anchors"] or (
            pair[1]["entities"] and pair[1]["actions"] and len(pair[1]["focus"]) >= 2
        )
    ]
    profiles.sort(
        key=lambda pair: (_profile_richness(pair[1]), pair[0].get("published_at", "")),
        reverse=True
    )

    clusters: list[dict] = []
    anchor_groups: dict[str, set[int]] = {}

    for row, profile in profiles:
        anchors = _profile_index_terms(profile)
        candidate_ids: set[int] = set()
        for anchor in anchors:
            candidate_ids.update(anchor_groups.get(anchor, set()))

        best_index, best_score = None, 0.0
        for group_index in sorted(candidate_ids):
            core = clusters[group_index]["core_profile"]
            score = event_pair_score(profile, core)
            if score >= 10.0 and score > best_score:
                best_index, best_score = group_index, score

        if best_index is None:
            group_index = len(clusters)
            clusters.append({
                "rows": [row],
                "core_profile": profile,
                "core_row": row
            })
            for anchor in anchors:
                anchor_groups.setdefault(anchor, set()).add(group_index)
        else:
            group_index = best_index
            clusters[group_index]["rows"].append(row)
            # فقط برای یافتن نامزدهای بعدی، نشانه‌های پیام ثبت می‌شوند؛
            # تصمیم عضویت پیام بعدی همچنان با هسته ثابت پرونده سنجیده می‌شود.
            for anchor in anchors:
                anchor_groups.setdefault(anchor, set()).add(group_index)

    result = []
    for group in clusters:
        items = group["rows"]
        by_channel: dict[str, list[dict]] = {}
        for row in items:
            key = str(row.get("channel_id") or row.get("channel_username") or row.get("channel_title") or "unknown")
            by_channel.setdefault(key, []).append(row)
        if len(by_channel) < max(2, int(min_channels or 2)):
            continue

        sources = []
        media_candidates = []
        relation_counts = {key: 0 for key in RELATION_LABELS}
        for key, source_posts in by_channel.items():
            source_posts.sort(key=lambda x: x.get("published_at", ""), reverse=True)
            first = source_posts[0]
            title = first.get("channel_title") or first.get("channel_username") or "کانال بدون نام"
            shown_posts = []
            for item in source_posts:
                relation = classify_relation(_lead_text(item.get("text") or ""))
                relation_counts[relation] = relation_counts.get(relation, 0) + 1
                item_profile = profile_for_row(item)
                if item.get("media_path") and media_url_for(item):
                    media_candidates.append({
                        "url": media_url_for(item),
                        "type": item.get("media_type") or "image",
                        "channel": title,
                        "published_at": item.get("published_at"),
                        "size": int(item.get("media_size") or 0),
                        "views": int(item.get("views") or 0),
                        "link": item.get("link")
                    })
            for item in (source_posts if include_all_messages else source_posts[:20]):
                relation = classify_relation(item.get("text") or "")
                shown_posts.append({
                    "text": item.get("text") or "",
                    "published_at": item.get("published_at"),
                    "link": item.get("link"),
                    "media_type": item.get("media_type"),
                    "media_url": media_url_for(item),
                    "media_size": int(item.get("media_size") or 0),
                    "views": int(item.get("views") or 0),
                    "relation_type": relation,
                    "relation_label": RELATION_LABELS.get(relation, "خبر تکمیلی")
                })
            sources.append({
                "key": key,
                "title": title,
                "username": first.get("channel_username"),
                "post_count": len(source_posts),
                "newest": first.get("published_at"),
                "items": shown_posts
            })

        sources.sort(key=lambda x: x.get("newest") or "", reverse=True)
        media_candidates.sort(key=lambda x:(x.get("views", 0), x.get("size", 0), x.get("type") == "video"), reverse=True)
        unique_media = []
        seen_media = set()
        seen_channels = set()
        for item in media_candidates:
            marker = (item["url"], item["channel"])
            if marker in seen_media or item["channel"] in seen_channels:
                continue
            seen_media.add(marker)
            seen_channels.add(item["channel"])
            unique_media.append(item)
            if len(unique_media) >= 5:
                break
        if len(unique_media) < 5:
            for item in media_candidates:
                marker = (item["url"], item["channel"])
                if marker in seen_media:
                    continue
                seen_media.add(marker)
                unique_media.append(item)
                if len(unique_media) >= 5:
                    break

        core_row = group["core_row"]
        sample = core_row.get("text") or ""
        first_line = next((line.strip(" •▪️🔹\t") for line in sample.splitlines() if line.strip()), sample)
        title = first_line[:115] + ("…" if len(first_line) > 115 else "")
        keyword_channels: dict[str, set[str]] = {}
        for item in items:
            channel_key = str(item.get("channel_id") or item.get("channel_username") or "")
            for word in tokenize(item.get("text") or ""):
                keyword_channels.setdefault(word, set()).add(channel_key)
        shared_keywords = sorted(
            (word for word, channel_set in keyword_channels.items() if len(channel_set) >= 2),
            key=lambda word: (-len(keyword_channels[word]), -len(word), word)
        )[:8]
        result.append({
            "title": title,
            "keywords": shared_keywords,
            "sample": sample[:500],
            "summary": editorial_summary(items),
            "channel_count": len(by_channel),
            "post_count": len(items),
            "channels": [x["title"] for x in sources],
            "sources": sources,
            "newest": max((x.get("published_at", "") for x in items), default=""),
            "oldest": min((x.get("published_at", "") for x in items), default=""),
            "media": unique_media,
            "representative_media": unique_media[0] if unique_media else None,
            "relation_counts": relation_counts,
            "relation_summary": " · ".join(
                RELATION_LABELS[key] + ": " + str(relation_counts.get(key, 0))
                for key in ("direct", "reaction", "analysis", "denial", "impact", "related")
                if relation_counts.get(key, 0)
            )
        })

    result.sort(key=lambda x:(x["channel_count"], x["post_count"], x["newest"]), reverse=True)
    for topic in result:
        signature = normalize_text(topic["title"]) + "|" + "|".join(sorted(str(x.get("key") or "") for x in topic["sources"]))
        topic["id"] = hashlib.sha1(signature.encode("utf-8")).hexdigest()[:16]
    return result



def normalize_channel(value: str) -> str:
    """Normalize a public channel handle or a Telegram channel/invite URL.

    Return prefixes are internal markers for already-joined private channels;
    the application never joins a private channel on the user's behalf.
    """
    raw = (value or "").strip()
    if not raw:
        raise HTTPException(400, "لینک یا شناسه کانال را وارد کن.")

    candidate = raw
    if "://" in raw or raw.lower().startswith(("t.me/", "www.t.me/", "telegram.me/")):
        parsed = urlsplit(raw if "://" in raw else "https://" + raw)
        host = (parsed.netloc or "").lower().split(":")[0]
        if host not in {"t.me", "www.t.me", "telegram.me", "www.telegram.me"}:
            raise HTTPException(400, "فقط لینک‌های تلگرام با دامنه t.me یا telegram.me قابل ثبت هستند.")
        parts = [part for part in parsed.path.split("/") if part]
        if not parts:
            raise HTTPException(400, "لینک کانال کامل نیست.")
        if parts[0] == "s":
            parts = parts[1:]
        if not parts:
            raise HTTPException(400, "شناسه کانال در لینک پیدا نشد.")
        if parts[0] == "joinchat" and len(parts) > 1:
            token = parts[1]
            if re.fullmatch(r"[A-Za-z0-9_-]{10,128}", token):
                return "invite:" + token
            raise HTTPException(400, "لینک دعوت خصوصی تلگرام معتبر نیست.")
        if parts[0].startswith("+"):
            token = parts[0][1:]
            if re.fullmatch(r"[A-Za-z0-9_-]{10,128}", token):
                return "invite:" + token
            raise HTTPException(400, "لینک دعوت خصوصی تلگرام معتبر نیست.")
        if parts[0] == "c" and len(parts) > 1 and re.fullmatch(r"\d{4,20}", parts[1]):
            return "privateid:" + parts[1]
        candidate = parts[0]
    else:
        candidate = raw.split("?", 1)[0].strip().strip("/").lstrip("@")
        if "/" in candidate:
            candidate = candidate.split("/", 1)[0]

    candidate = candidate.strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{5,64}", candidate):
        raise HTTPException(400, "شناسه کانال معتبر نیست. لینک عمومی یا نام کاربری کانال را وارد کن.")
    return candidate

async def resolve_channel_entity(tg: TelegramClient, row: dict):
    """Resolve a saved channel using the session's cached channel ID first."""
    entity_id = str(row.get("entity_id") or "").strip()
    if entity_id.isdigit():
        try:
            entity = await tg.get_entity(PeerChannel(int(entity_id)))
            if isinstance(entity, Channel) and getattr(entity, "broadcast", False):
                return entity
        except Exception:
            logging.info("Cached Telegram channel ID could not be resolved; trying username.")
    username = str(row.get("username") or "")
    if username.startswith("private_"):
        raise ValueError("دسترسی به کانال خصوصی از نشست فعلی تلگرام تأیید نشد. عضویت حساب را بررسی کن.")
    return await tg.get_entity(username)

async def get_client() -> TelegramClient:
    global client
    if not api_id or not api_hash:
        raise HTTPException(400, "ابتدا API ID و API Hash را وارد کن.")
    if client is None:
        client = TelegramClient(str(SESSION_FILE), api_id, api_hash)
    if not client.is_connected():
        await client.connect()
    return client


def channel_post_link(row: dict, message_id: int) -> str:
    username = str(row.get("username") or "")
    if username.startswith("private_"):
        raw_id = str(row.get("entity_id") or "").strip()
        if raw_id.isdigit():
            return "https://t.me/c/" + raw_id + "/" + str(message_id)
    return "https://t.me/" + username + "/" + str(message_id)

async def fetch_channel(row: dict) -> int:
    global last_poll
    tg = await get_client()
    if not await tg.is_user_authorized():
        raise HTTPException(401, "حساب تلگرام متصل نیست.")
    while True:
        try:
            entity = await resolve_channel_entity(tg, row)
            break
        except FloodWaitError as exc:
            delay = max(1, int(getattr(exc, "seconds", 1)) + 1)
            logging.warning("Telegram FloodWait resolving %s: waiting %s seconds", row["username"], delay)
            await asyncio.sleep(delay)
    if not isinstance(entity, Channel) or not getattr(entity, "broadcast", False):
        raise ValueError("این شناسه، کانال عمومی قابل مشاهده نیست.")
    last_id = int(row["last_message_id"] or 0)
    if last_id:
        messages = [m async for m in tg.iter_messages(entity, min_id=last_id, reverse=True, limit=200)]
    else:
        messages = [m async for m in tg.iter_messages(entity, limit=50)]
        messages.sort(key=lambda m:m.id)
    max_id, inserted = last_id, 0
    for msg in messages:
        if not msg or not msg.id:
            continue
        max_id = max(max_id, msg.id)
        text = clean_message_text(msg.message or "")
        kind, saved_path = None, None
        mime = getattr(getattr(msg, "file", None), "mime_type", None)
        if msg.photo:
            kind = "image"
        elif mime and mime.startswith("image/"):
            kind = "image"
        elif mime and mime.startswith("video/"):
            kind = "video"
        file_info = getattr(msg, "file", None)
        if kind and file_info and (getattr(file_info, "size", 0) or 0) <= MAX_MEDIA_BYTES:
            ext = getattr(file_info, "ext", None) or (".jpg" if kind=="image" else ".mp4")
            safe = re.sub(r"[^A-Za-z0-9_-]", "_", row["username"])
            target = MEDIA_DIR / (safe + "_" + str(msg.id) + ext)
            try:
                if not target.exists():
                    await tg.download_media(msg, file=str(target))
                if target.exists():
                    saved_path = target.name
            except Exception:
                logging.exception("Media download failed for %s/%s", row["username"], msg.id)
        published = msg.date.astimezone(timezone.utc).isoformat() if msg.date else now_iso()
        link = channel_post_link(row, msg.id)
        with db() as con:
            cur = con.execute("""INSERT OR IGNORE INTO posts
                (channel_id,message_id,channel_username,channel_title,text,published_at,link,media_type,media_path)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (row["id"],msg.id,row["username"],getattr(entity,"title",None) or row.get("title"),
                 text,published,link,kind,saved_path))
            inserted += cur.rowcount
    with db() as con:
        con.execute("UPDATE channels SET last_message_id=?,title=?,entity_id=?,accessible=1,status='فعال' WHERE id=?",
                    (max_id,getattr(entity,"title",None),str(entity.id),row["id"]))
    return inserted

async def poll_all() -> int:
    global last_poll
    async with poll_lock:
        tg = await get_client()
        if not await tg.is_user_authorized():
            raise HTTPException(401, "حساب تلگرام متصل نیست.")
        with db() as con:
            channels = [dict(x) for x in con.execute("SELECT * FROM channels ORDER BY id")]
        total = 0
        for row in channels:
            try:
                total += await fetch_channel(row)
            except Exception as exc:
                logging.exception("Channel polling failed: %s", row["username"])
                with db() as con:
                    con.execute("UPDATE channels SET accessible=0,status=? WHERE id=?", ("خطا: "+str(exc)[:140],row["id"]))
        last_poll = now_iso()
        return total

async def monitor_loop():
    global monitoring
    while monitoring:
        try:
            await poll_all()
        except Exception:
            logging.exception("Scheduled poll failed")
        await asyncio.sleep(POLL_SECONDS)

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    clear_unsaved_search_media()
    for stale_export in BANK_DIR.glob('export-*.zip'):
        try:
            stale_export.unlink(missing_ok=True)
        except OSError:
            logging.exception('Could not remove stale bank export: %s', stale_export)
    if api_id and api_hash and SESSION_FILE.with_suffix(".session").exists():
        try:
            tg = await get_client()
            if not await tg.is_user_authorized():
                await tg.disconnect()
        except Exception:
            logging.exception("Automatic Telegram session restore failed")
    yield
    global monitoring, client
    monitoring = False
    if client and client.is_connected():
        await client.disconnect()
    clear_unsaved_search_media()

USER_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
BANK_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Otagh Rasad Tabyeen", version=APP_VERSION, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

class TelegramSetup(BaseModel):
    api_id: int
    api_hash: str = Field(min_length=10)
    phone: str = Field(min_length=7)
class VerifyInput(BaseModel):
    code: str = Field(min_length=3, max_length=12)
    password: str = ""
class ChannelInput(BaseModel):
    input: str
    name: str = ""

class SearchRequest(BaseModel):
    start_date: str
    end_date: str
    min_channels: int = Field(default=2, ge=2, le=30)
    max_per_channel: int = Field(default=1000, ge=1, le=50000)
    tz_offset_minutes: int = Field(default=0, ge=-840, le=840)
    mode: str = "topics"
    keywords: str = ""
    keyword_match: str = "any"
    query_text: str = ""
    channel_ids: list[int] | None = None

class ReportRequest(BaseModel):
    topic_id: str = Field(min_length=8, max_length=40)
    min_channels: int = Field(default=2, ge=2, le=30)

@app.get("/")
def home():
    return FileResponse(INDEX_FILE)

@app.get("/api/health")
def health():
    return {"ok":True,"version":APP_VERSION}

@app.get("/api/status")
async def status():
    connected = bool(client and client.is_connected() and await client.is_user_authorized())
    with db() as con:
        channels = con.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
    topics_now = build_topics(current_search, int(search_meta.get("min_channels", 2))) if current_search else []
    return {
        "connected": connected,
        "monitoring": False,
        "channel_count": channels,
        "post_count": len(current_search),
        "topic_count": len(topics_now),
        "last_poll": search_meta.get("searched_at"),
        "search_active": bool(current_search),
        "search_meta": search_meta
    }

def parse_search_dates(body: SearchRequest) -> tuple[datetime, datetime]:
    try:
        start_date = date.fromisoformat(body.start_date)
        end_date = date.fromisoformat(body.end_date)
    except ValueError:
        raise HTTPException(400, "تاریخ شروع یا پایان معتبر نیست.")
    if end_date < start_date:
        raise HTTPException(400, "تاریخ پایان نباید پیش از تاریخ شروع باشد.")
    if (end_date - start_date).days > 365:
        raise HTTPException(400, "بازه هر جست‌وجو حداکثر می‌تواند یک سال باشد.")
    local_tz = timezone(timedelta(minutes=-body.tz_offset_minutes))
    start_dt = datetime.combine(start_date, time.min).replace(tzinfo=local_tz).astimezone(timezone.utc)
    end_dt = datetime.combine(end_date + timedelta(days=1), time.min).replace(tzinfo=local_tz).astimezone(timezone.utc) - timedelta(microseconds=1)
    return start_dt, end_dt

def clear_unsaved_search_media() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    for item in MEDIA_DIR.glob("search_*"):
        try:
            if item.is_file():
                item.unlink()
        except OSError:
            logging.exception("Could not clear previous unsaved search media: %s", item)

async def scan_channel_for_range(
    tg: TelegramClient,
    row: dict,
    start_dt: datetime,
    end_dt: datetime,
    limit: int,
    keywords: list[str] | None = None,
    keyword_match: str = "any",
    query_text: str = "",
    query_profile: dict | None = None,
    on_batch=None,
    on_wait=None
) -> list[dict]:
    entity = await resolve_channel_entity(tg, row)
    if not isinstance(entity, Channel) or not getattr(entity, "broadcast", False):
        raise ValueError("این منبع کانال قابل مشاهده نیست.")

    found: list[dict] = []
    media_download_count = 0
    remaining = max(1, int(limit))
    offset_id = 0
    reached_start = False

    # تاریخچه در صفحه‌های ۱۰۰تایی خوانده می‌شود تا اگر FloodWait رخ داد،
    # همان صفحه پس از مکث تلگرام دوباره دریافت شود.
    while remaining > 0 and not reached_start:
        page_limit = min(100, remaining)
        while True:
            try:
                batch = [message async for message in tg.iter_messages(
                    entity,
                    offset_date=(end_dt + timedelta(seconds=1)) if offset_id == 0 else None,
                    offset_id=offset_id,
                    limit=page_limit,
                    wait_time=1
                )]
                break
            except FloodWaitError as exc:
                delay = max(1, int(getattr(exc, "seconds", 1)) + 1)
                logging.warning("Telegram FloodWait for %s: waiting %s seconds before retry", row["username"], delay)
                if on_wait:
                    await on_wait(delay)
                await asyncio.sleep(delay)

        if not batch:
            break
        remaining -= len(batch)
        page_found: list[dict] = []

        for msg in batch:
            if not msg or not msg.id:
                continue
            published_dt = msg.date.astimezone(timezone.utc) if msg.date else utc_now()
            if published_dt < start_dt:
                reached_start = True
                break
            if published_dt > end_dt:
                continue

            text_value = clean_message_text(msg.message or "")
            if not text_value and not msg.media:
                continue
            if query_profile and not matches_manual_query(text_value, query_text, query_profile):
                continue
            if not query_profile and keywords and not message_matches_keywords(text_value, keywords, keyword_match):
                continue

            media_type, saved_path, media_size = None, None, 0
            file_info = getattr(msg, "file", None)
            mime = getattr(file_info, "mime_type", None)
            if msg.photo or (mime and mime.startswith("image/")):
                media_type = "image"
            elif mime and mime.startswith("video/"):
                media_type = "video"
            if media_type and file_info:
                media_size = int(getattr(file_info, "size", 0) or 0)
                if 0 < media_size <= MAX_MEDIA_BYTES and media_download_count < MAX_MEDIA_FILES_PER_CHANNEL:
                    ext = getattr(file_info, "ext", None) or (".jpg" if media_type == "image" else ".mp4")
                    ext = re.sub(r"[^A-Za-z0-9.]", "", ext) or (".jpg" if media_type == "image" else ".mp4")
                    safe = re.sub(r"[^A-Za-z0-9_-]", "_", row["username"])
                    target = MEDIA_DIR / ("search_" + safe + "_" + str(msg.id) + ext)
                    try:
                        if not target.exists():
                            await asyncio.wait_for(tg.download_media(msg, file=str(target)), timeout=12)
                        if target.exists():
                            saved_path = target.name
                            media_download_count += 1
                    except Exception:
                        logging.exception("Media download failed for %s/%s", row["username"], msg.id)

            page_found.append({
                "channel_id": row["id"],
                "channel_username": row["username"],
                "channel_title": getattr(entity, "title", None) or row.get("title") or ("@" + row["username"]),
                "message_id": msg.id,
                "text": text_value,
                "published_at": published_dt.isoformat(),
                "link": channel_post_link(row, msg.id),
                "media_type": media_type,
                "media_path": saved_path,
                "media_size": media_size,
                "views": int(getattr(msg, "views", 0) or 0),
                "bank_id": None,
                "relation_type": classify_relation(text_value),
                "relation_label": RELATION_LABELS.get(classify_relation(text_value), "خبر تکمیلی")
            })

        if page_found:
            found.extend(page_found)
            if on_batch:
                await on_batch(page_found)

        next_offset_id = int(batch[-1].id)
        if next_offset_id <= 0 or next_offset_id == offset_id or len(batch) < page_limit:
            break
        offset_id = next_offset_id
        if remaining > 0 and not reached_start:
            await asyncio.sleep(1)

    with db() as con:
        con.execute("UPDATE channels SET title=?,entity_id=?,accessible=1,status='دسترسی تأیید شد' WHERE id=?",
                    (getattr(entity, "title", None), str(entity.id), row["id"]))
    return found

def select_channels_for_search(available_channels: list[dict], selected_ids: list[int] | None) -> list[dict]:
    if selected_ids is None:
        return list(available_channels)
    wanted = {int(value) for value in selected_ids if int(value) > 0}
    selected = [row for row in available_channels if int(row.get("id") or 0) in wanted]
    if not selected:
        raise HTTPException(400, "حداقل یک کانال را برای جست‌وجو انتخاب کن.")
    return selected


@app.post("/api/search")
async def run_search(body: SearchRequest):
    global current_search, search_meta
    tg = await get_client()
    if not await tg.is_user_authorized():
        raise HTTPException(401, "ابتدا حساب تلگرام را متصل کن.")
    with db() as con:
        all_channels = [dict(x) for x in con.execute("SELECT * FROM channels ORDER BY id")]
    if not all_channels:
        raise HTTPException(400, "هنوز کانالی در مدیریت منابع ثبت نشده است.")
    channels = select_channels_for_search(all_channels, body.channel_ids)
    start_dt, end_dt = parse_search_dates(body)

    mode = str(body.mode or "topics").strip().lower()
    if mode not in ("topics", "keywords"):
        raise HTTPException(400, "نوع جست‌وجو معتبر نیست.")
    query_text = (body.query_text or body.keywords or "").strip()
    keywords = parse_keywords(body.keywords or body.query_text)
    query_profile = extract_event_profile(query_text) if mode == "keywords" and query_text else None
    if mode == "keywords" and not query_text:
        raise HTTPException(400, "شرح رویداد یا عبارت مورد جست‌وجو را وارد کن.")
    keyword_match = "all" if body.keyword_match == "all" else "any"

    async def event_stream():
        global current_search, search_meta
        async with search_lock:
            current_search = []
            errors = []
            completed = successful = 0
            clear_unsaved_search_media()
            queue: asyncio.Queue = asyncio.Queue()
            search_meta = {
                "start_date": body.start_date, "end_date": body.end_date,
                "min_channels": body.min_channels, "tz_offset_minutes": body.tz_offset_minutes,
                "scanned_channels": len(channels), "successful_channels": 0,
                "completed_channels": 0, "max_per_channel": body.max_per_channel,
                "selected_channel_ids": [int(row["id"]) for row in channels],
                "selected_channels": [row.get("username") for row in channels],
                "mode": mode, "keywords": keywords, "query_text": query_text, "keyword_match": keyword_match,
                "searched_at": now_iso(), "errors": []
            }
            yield json.dumps({
                "type":"started", "channel_count":len(channels),
                "mode":mode, "keywords":keywords, "search_meta":search_meta
            }, ensure_ascii=False) + "\n"

            # حداکثر دو کانال هم‌زمان بررسی می‌شوند؛ مکث FloodWait هر کانال مستقل رعایت می‌شود.
            semaphore = asyncio.Semaphore(2)

            async def scan_one(row):
                async with semaphore:
                    async def publish_batch(items):
                        await queue.put(("batch", row, items))
                    async def publish_wait(seconds):
                        await queue.put(("wait", row, seconds))
                    try:
                        await scan_channel_for_range(
                            tg, row, start_dt, end_dt, body.max_per_channel,
                            keywords=keywords if mode == "keywords" else None,
                            keyword_match=keyword_match,
                            query_text=query_text if mode == "keywords" else "",
                            query_profile=query_profile if mode == "keywords" else None,
                            on_batch=publish_batch,
                            on_wait=publish_wait
                        )
                        await queue.put(("done", row, None))
                    except Exception as exc:
                        logging.exception("Date range search failed for %s", row["username"])
                        await queue.put(("done", row, exc))

            tasks = [asyncio.create_task(scan_one(row)) for row in channels]
            try:
                while completed < len(channels):
                    event_type, row, payload = await queue.get()
                    wait_seconds = None
                    if event_type == "batch":
                        current_search.extend(payload)
                        current_search.sort(key=lambda x:x.get("published_at", ""), reverse=True)
                    elif event_type == "wait":
                        wait_seconds = int(payload)
                    else:
                        completed += 1
                        if payload is None:
                            successful += 1
                            with db() as con:
                                con.execute("UPDATE channels SET accessible=1,status='دسترسی تأیید شد' WHERE id=?", (row["id"],))
                        else:
                            message = str(payload).strip() or payload.__class__.__name__
                            errors.append({"channel":row["username"],"error":message[:180]})
                            with db() as con:
                                con.execute("UPDATE channels SET accessible=0,status=? WHERE id=?",
                                            ("خطا: " + message[:120], row["id"]))

                    topics_found = build_topics(current_search, body.min_channels) if mode == "topics" else []
                    search_meta.update({
                        "completed_channels":completed, "successful_channels":successful,
                        "errors":list(errors), "searched_at":now_iso(),
                        "post_count":len(current_search), "topic_count":len(topics_found)
                    })
                    yield json.dumps({
                        "type":"progress", "completed_channels":completed,
                        "channel_count":len(channels), "successful_channels":successful,
                        "post_count":len(current_search), "topic_count":len(topics_found),
                        "topics":topics_found, "errors":errors, "search_meta":search_meta,
                        "last_channel":row["username"], "mode":mode,
                        "wait_seconds":wait_seconds
                    }, ensure_ascii=False) + "\n"

                search_meta["finished_at"] = now_iso()
                final_topics = build_topics(current_search, body.min_channels) if mode == "topics" else []
                summary = (
                    str(len(current_search)) + " پیام مرتبط با شرح رویداد پیدا شد."
                    if mode == "keywords" else
                    str(len(current_search)) + " پیام بررسی شد؛ " + str(len(final_topics)) + " سوژه مشترک شناسایی شد."
                )
                yield json.dumps({
                    "type":"complete", "ok":True, "message":summary,
                    "post_count":len(current_search), "topic_count":len(final_topics),
                    "channel_count":len(channels), "errors":errors,
                    "search_meta":search_meta, "mode":mode
                }, ensure_ascii=False) + "\n"
            finally:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    return StreamingResponse(event_stream(), media_type="application/x-ndjson",
        headers={"Cache-Control":"no-cache, no-transform","X-Accel-Buffering":"no"})
@app.post("/api/tg/send-code")

async def send_code(body:TelegramSetup):
    global api_id, api_hash, phone_number, pending_code_hash
    api_id, api_hash, phone_number = body.api_id, body.api_hash.strip(), body.phone.strip()
    save_config()
    tg = await get_client()
    try:
        sent = await tg.send_code_request(phone_number)
        pending_code_hash = sent.phone_code_hash
        return {"ok":True,"message":"کد ورود تلگرام ارسال شد؛ آن را در همین صفحه وارد کن."}
    except Exception as exc:
        raise HTTPException(400,"ارسال کد ناموفق بود: "+str(exc)[:180])

@app.post("/api/tg/verify-code")
async def verify_code(body:VerifyInput):
    global pending_code_hash
    if not pending_code_hash or not phone_number:
        raise HTTPException(400,"ابتدا کد ورود را درخواست کن.")
    tg = await get_client()
    try:
        await tg.sign_in(phone=phone_number,code=body.code.strip(),phone_code_hash=pending_code_hash)
    except SessionPasswordNeededError:
        if not body.password:
            raise HTTPException(400,"رمز دومرحله‌ای تلگرام را وارد کن.")
        await tg.sign_in(password=body.password)
    except (PhoneCodeInvalidError,PhoneCodeExpiredError):
        raise HTTPException(400,"کد ورود نامعتبر یا منقضی شده است.")
    pending_code_hash = None
    return {"ok":True,"message":"حساب تلگرام متصل شد؛ نشست روی همین رایانه ذخیره شده است."}

@app.get("/api/tg/check")
async def tg_check():
    connected = bool(client and client.is_connected() and await client.is_user_authorized())
    return {"connected":connected,"message":"اتصال برقرار است." if connected else "اتصال برقرار نیست."}

@app.post("/api/tg/logout")
async def tg_logout():
    global client, monitoring
    monitoring = False
    if client and client.is_connected():
        await client.log_out()
        await client.disconnect()
    client = None
    try:
        SESSION_FILE.with_suffix(".session").unlink(missing_ok=True)
    except Exception:
        logging.exception("Could not delete local session file")
    return {"ok":True,"message":"نشست محلی حذف شد. برای اتصال دوباره باید ورود کنی."}

@app.get("/api/channels")
def list_channels():
    with db() as con:
        rows=[dict(r) for r in con.execute("SELECT * FROM channels ORDER BY category,title,id")]
    return {"items":[{"id":r["id"],"username":("@"+r["username"]) if not str(r["username"]).startswith("private_") else "کانال خصوصی",
                      "full_link":("https://t.me/"+r["username"]) if not str(r["username"]).startswith("private_") else "",
                      "title":r["title"], "category":r.get("category") or "سایر منابع",
                      "status":r["status"],"accessible":bool(r["accessible"])} for r in rows],
            "count":len(rows), "max_channels":MAX_CHANNELS}

@app.post("/api/channels")
async def add_channel(body: ChannelInput):
    tg = await get_client()
    if not await tg.is_user_authorized():
        raise HTTPException(401, "ابتدا حساب تلگرام را از بخش تنظیمات متصل کن.")

    normalized = normalize_channel(body.input)
    try:
        entity = None
        stored_username = normalized
        if normalized.startswith("invite:"):
            invite_hash = normalized.split(":", 1)[1]
            invite_info = await tg(CheckChatInviteRequest(invite_hash))
            if not isinstance(invite_info, ChatInviteAlready):
                raise HTTPException(
                    400,
                    "این لینک مربوط به کانال خصوصی است و حساب متصل هنوز عضو آن نیست. ابتدا از داخل تلگرام عضو کانال شو، سپس همین لینک را ثبت کن."
                )
            entity = invite_info.chat
            if not isinstance(entity, Channel) or not getattr(entity, "broadcast", False):
                raise HTTPException(400, "لینک دعوت به یک کانال عمومی/خبری قابل ثبت منتهی نمی‌شود.")
            stored_username = entity.username or ("private_" + str(entity.id))
        elif normalized.startswith("privateid:"):
            channel_id = int(normalized.split(":", 1)[1])
            entity = await tg.get_entity(PeerChannel(channel_id))
            if not isinstance(entity, Channel) or not getattr(entity, "broadcast", False):
                raise HTTPException(400, "این شناسه به یک کانال قابل مشاهده منتهی نمی‌شود.")
            stored_username = entity.username or ("private_" + str(entity.id))
        else:
            while True:
                try:
                    entity = await tg.get_entity(normalized)
                    break
                except FloodWaitError as exc:
                    delay = max(1, int(getattr(exc, "seconds", 1)) + 1)
                    logging.warning("Telegram FloodWait resolving channel %s: wait %s seconds", normalized, delay)
                    await asyncio.sleep(delay)

        if not isinstance(entity, Channel) or not getattr(entity, "broadcast", False):
            raise HTTPException(400, "این شناسه به یک کانال خبری قابل مشاهده منتهی نمی‌شود؛ لینک کانال را بررسی کن.")
        if getattr(entity, "username", None):
            stored_username = entity.username

        display_title = body.name.strip() or getattr(entity, "title", None) or ("@" + (entity.username or stored_username))
        with db() as con:
            existing = con.execute("SELECT id FROM channels WHERE username=?", (stored_username,)).fetchone()
            if existing:
                return {"ok": True, "message": "این کانال از قبل در فهرست منابع ثبت شده است."}
            count = int(con.execute("SELECT COUNT(*) FROM channels").fetchone()[0])
            if count >= MAX_CHANNELS:
                raise HTTPException(400, "ظرفیت ثبت منابع تکمیل شده است؛ حداکثر ۱۵۰ کانال می‌توان ثبت کرد.")
            con.execute(
                """INSERT OR IGNORE INTO channels(username,title,entity_id,accessible,status,created_at,category)
                   VALUES(?,?,?,?,?,?,?)""",
                (stored_username, display_title, str(entity.id), 1, "آماده پایش", now_iso(), "سایر منابع")
            )
        return {"ok": True, "message": "کانال ثبت شد؛ دسترسی حساب تلگرام تأیید شد."}
    except HTTPException:
        raise
    except FloodWaitError as exc:
        delay = max(1, int(getattr(exc, "seconds", 1)))
        raise HTTPException(429, "تلگرام موقتاً محدودیت گذاشته است. " + str(delay) + " ثانیه بعد دوباره تلاش کن.")
    except Exception as exc:
        logging.exception("Could not register Telegram channel from %r", body.input)
        detail = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(400, "ثبت کانال انجام نشد: " + detail[:220])

@app.delete("/api/channels/{channel_id}")
def delete_channel(channel_id:int):
    with db() as con:
        cur=con.execute("DELETE FROM channels WHERE id=?",(channel_id,))
        if cur.rowcount == 0:
            raise HTTPException(404,"کانال پیدا نشد.")
    return {"ok":True}

@app.post("/api/monitor/start")
async def start_monitor():
    global monitoring, monitor_task
    tg = await get_client()
    if not await tg.is_user_authorized():
        raise HTTPException(401,"ابتدا حساب تلگرام را متصل کن.")
    with db() as con:
        n=con.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
    if n == 0:
        raise HTTPException(400,"ابتدا کانال‌های موردنظر را ثبت کن.")
    if not monitoring:
        monitoring=True
        monitor_task=asyncio.create_task(monitor_loop())
    return {"ok":True,"message":"پایش زنده آغاز شد؛ بررسی منابع هر دو دقیقه انجام می‌شود."}

@app.post("/api/monitor/stop")
async def stop_monitor():
    global monitoring
    monitoring=False
    return {"ok":True,"message":"پایش متوقف شد."}

@app.post("/api/monitor/poll")
async def manual_poll():
    new_count=await poll_all()
    return {"ok":True,"new_posts":new_count,"message":str(new_count)+" مطلب جدید دریافت شد."}

def media_file_for(row: dict) -> Path | None:
    name = row.get("media_path")
    if not name:
        return None
    safe_name = Path(name).name
    bank_id = row.get("bank_id")
    if bank_id:
        root = bank_directories.get(str(bank_id)) or (BANK_DIR / str(bank_id))
        candidate = (root / "media" / safe_name).resolve()
        if candidate.is_relative_to((root / "media").resolve()):
            return candidate
        return None
    candidate = (MEDIA_DIR / safe_name).resolve()
    if candidate.is_relative_to(MEDIA_DIR.resolve()):
        return candidate
    return None

def active_posts(q: str = "", limit: int = 6000) -> list[dict]:
    rows = current_search
    if q.strip():
        needle = normalize_text(q)
        rows = [r for r in rows if needle in normalize_text((r.get("text") or "") + " " + (r.get("channel_title") or "") + " " + (r.get("channel_username") or ""))]
    result = []
    for row in sorted(rows, key=lambda x:x.get("published_at", ""), reverse=True)[:max(1, min(limit, 12000))]:
        item = dict(row)
        item["media_url"] = media_url_for(item)
        item["channel_title"] = item.get("channel_title") or item.get("channel_username")
        result.append(item)
    return result


def build_manual_source_groups(rows: list[dict], query: str = "", topic_title: str = "") -> list[dict]:
    """Group manual-search hits by registered Telegram source."""
    needle = normalize_text(query)
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        key = str(row.get("channel_id") or row.get("channel_username") or row.get("channel_title") or "unknown")
        if needle and needle not in normalize_text(
            (row.get("text") or "") + " " +
            (row.get("channel_title") or "") + " " +
            (row.get("channel_username") or "")
        ):
            continue
        grouped.setdefault(key, []).append(row)

    sources = []
    for key, source_posts in grouped.items():
        source_posts.sort(key=lambda x: x.get("published_at", ""), reverse=True)
        first = source_posts[0]
        title = first.get("channel_title") or first.get("channel_username") or "خبرگزاری بدون نام"
        items = []
        media_candidates = []
        for row in source_posts:
            relation = classify_relation(row.get("text") or "")
            item = {
                "text": row.get("text") or "",
                "published_at": row.get("published_at"),
                "link": row.get("link"),
                "media_type": row.get("media_type"),
                "media_url": media_url_for(row),
                "media_size": int(row.get("media_size") or 0),
                "views": int(row.get("views") or 0),
                "relation_type": relation,
                "relation_label": RELATION_LABELS.get(relation, "گزارش مستقیم")
            }
            items.append(item)
            if item["media_url"] and item["media_type"] in ("image", "video"):
                media_candidates.append({
                    "url": item["media_url"],
                    "type": item["media_type"],
                    "views": item["views"],
                    "size": item["media_size"],
                    "link": item["link"],
                    "published_at": item["published_at"]
                })

        # Prefer an actual image for the outlet cover. Use video only when
        # the source has no image attachment in the matched search results.
        image_candidates = [item for item in media_candidates if item["type"] == "image"]
        candidates = image_candidates or media_candidates
        candidates.sort(
            key=lambda item: (
                int(item.get("views") or 0),
                int(item.get("size") or 0),
                item.get("published_at") or ""
            ),
            reverse=True
        )
        cover = dict(candidates[0]) if candidates else None
        sources.append({
            "key": key,
            "title": title,
            "username": first.get("channel_username"),
            "topic_title": topic_title or query,
            "summary": editorial_summary(source_posts),
            "post_count": len(source_posts),
            "newest": first.get("published_at"),
            "cover": cover,
            "items": items
        })

    sources.sort(key=lambda source: source.get("newest") or "", reverse=True)
    return sources


@app.get("/api/manual-results")
def manual_results(q: str = ""):
    if search_meta.get("mode") != "keywords":
        return {
            "query_text": "",
            "source_count": 0,
            "post_count": 0,
            "sources": [],
            "search_meta": search_meta
        }
    sources = build_manual_source_groups(current_search, q, search_meta.get("query_text") or q)
    return {
        "query_text": search_meta.get("query_text") or "",
        "source_count": len(sources),
        "post_count": sum(source["post_count"] for source in sources),
        "sources": sources,
        "search_meta": search_meta
    }


@app.post("/api/search/clear")
def clear_search():
    global current_search, search_meta
    current_search = []
    search_meta = {}
    clear_unsaved_search_media()
    return {"ok": True, "message": "نتایج جست‌وجوی جاری پاک شد."}

@app.get("/api/posts")
def posts(q: str = "", limit: int = 150):
    return {"items": active_posts(q, limit)}

@app.get("/api/topics/{topic_id}/messages")
def topic_messages(topic_id: str, min_channels: int = 2):
    found = build_topics(
        current_search,
        max(2, min(30, min_channels)),
        include_all_messages=True
    )
    topic = next((item for item in found if str(item.get("id")) == str(topic_id)), None)
    if not topic:
        raise HTTPException(404, "سوژه پیدا نشد یا دیگر در جست‌وجوی جاری وجود ندارد.")
    return {
        "id": topic["id"],
        "title": topic["title"],
        "post_count": topic["post_count"],
        "sources": topic["sources"]
    }


@app.get("/api/topics")
def topics(q: str = "", min_channels: int = 2, limit: int = 100):
    found = build_topics(current_search, max(2, min(30, min_channels)))
    if q.strip():
        needle = normalize_text(q)
        found = [topic for topic in found if needle in normalize_text(topic.get("title", "") + " " + topic.get("sample", "") + " " + " ".join(topic.get("channels", [])) + " " + " ".join(item.get("text", "") for source in topic.get("sources", []) for item in source.get("items", [])))]
    return {"items": found[:max(1, min(limit, 500))], "min_channels": max(2, min(30, min_channels))}

@app.get("/api/export.csv")
def export_csv():
    rows = active_posts("", 12000)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["channel","username","published_at","text","link","media_type"])
    for row in rows:
        writer.writerow([row.get("channel_title"),row.get("channel_username"),row.get("published_at"),row.get("text"),row.get("link"),row.get("media_type")])
    payload = "\ufeff" + out.getvalue()
    return StreamingResponse(iter([payload]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":"attachment; filename=otagh-rasad-current-search.csv"})

@app.post("/api/bank/export")
def export_bank():
    if not current_search:
        raise HTTPException(400, "هنوز نتیجه‌ای برای ذخیره وجود ندارد. ابتدا جست‌وجو کن.")
    manifest = {
        "format": "otagh-rasad-bank",
        "version": 1,
        "created_at": now_iso(),
        "search_meta": search_meta,
        "posts": []
    }
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    archive_path = BANK_DIR / ("export-" + uuid.uuid4().hex + ".zip")
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for index, row in enumerate(current_search):
            item = dict(row)
            item.pop("media_url", None)
            item.pop("bank_id", None)
            path_on_disk = media_file_for(row)
            if path_on_disk and path_on_disk.is_file():
                archive_name = "media/" + str(index).zfill(6) + "_" + Path(path_on_disk.name).name
                archive.write(path_on_disk, archive_name)
                item["media_file"] = archive_name
            else:
                item["media_file"] = None
            item.pop("media_path", None)
            manifest["posts"].append(item)
        archive.writestr("database.json", json.dumps(manifest, ensure_ascii=False, separators=(",",":")))
    return FileResponse(archive_path, media_type="application/zip",
        filename="otagh-rasad-bank-" + stamp + ".zip",
        background=BackgroundTask(lambda: archive_path.unlink(missing_ok=True)))

@app.post("/api/bank/import")
async def import_bank(file: UploadFile = File(...)):
    global current_search, search_meta
    bank_id = uuid.uuid4().hex[:16]
    bank_root = BANK_DIR / bank_id
    tmp_file = BANK_DIR / (bank_id + ".upload")
    BANK_DIR.mkdir(parents=True, exist_ok=True)
    total = 0
    try:
        with tmp_file.open("wb") as target:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_BANK_BYTES:
                    raise HTTPException(413, "حجم فایل بانک از سقف هشت گیگابایت بیشتر است.")
                target.write(chunk)
        with zipfile.ZipFile(tmp_file, "r") as archive:
            names = archive.namelist()
            if "database.json" not in names:
                raise HTTPException(400, "فایل انتخاب‌شده بانک اتاق رصد تبیین نیست؛ database.json پیدا نشد.")
            if len(names) > 20000 or sum(x.file_size for x in archive.infolist()) > 16 * 1024 * 1024 * 1024:
                raise HTTPException(413, "ساختار یا حجم فایل بانک بیش از حد مجاز است.")
            raw = json.loads(archive.read("database.json").decode("utf-8"))
            if raw.get("format") != "otagh-rasad-bank" or not isinstance(raw.get("posts"), list):
                raise HTTPException(400, "ساختار بانک معتبر نیست.")
            (bank_root / "media").mkdir(parents=True, exist_ok=True)
            for info in archive.infolist():
                name = info.filename.replace("\\", "/")
                if not name.startswith("media/") or info.is_dir():
                    continue
                parts = Path(name).parts
                if any(part in ("..", "") for part in parts) or len(parts) != 2:
                    raise HTTPException(400, "مسیر رسانه داخل بانک امن نیست.")
                filename = Path(parts[-1]).name
                if not filename:
                    continue
                target = bank_root / "media" / filename
                target.write_bytes(archive.read(info))
            imported = []
            for entry in raw["posts"]:
                if not isinstance(entry, dict):
                    continue
                item = dict(entry)
                media_file = item.pop("media_file", None)
                item["media_path"] = Path(media_file).name if media_file else None
                item["bank_id"] = bank_id
                if item["media_path"] and not (bank_root / "media" / item["media_path"]).is_file():
                    item["media_path"] = None
                    item["media_type"] = None
                imported.append(item)
            current_search = imported
            search_meta = dict(raw.get("search_meta") or {})
            search_meta["loaded_bank"] = True
            search_meta["bank_created_at"] = raw.get("created_at")
            search_meta["loaded_at"] = now_iso()
            bank_directories[bank_id] = bank_root
        return {
            "ok": True,
            "message": "بانک قبلی بارگذاری شد؛ " + str(len(current_search)) + " پیام و سوژه‌های آن آماده نمایش است.",
            "post_count": len(current_search),
            "topic_count": len(build_topics(current_search, int(search_meta.get("min_channels", 2)))),
            "search_meta": search_meta
        }
    except HTTPException:
        if bank_root.exists():
            import shutil
            shutil.rmtree(bank_root, ignore_errors=True)
        raise
    except Exception as exc:
        if bank_root.exists():
            import shutil
            shutil.rmtree(bank_root, ignore_errors=True)
        raise HTTPException(400, "خواندن فایل بانک ناموفق بود: " + str(exc)[:180])
    finally:
        try:
            tmp_file.unlink(missing_ok=True)
        except OSError:
            pass

@app.get("/bank-media/{bank_id}/{filename}")
def bank_media(bank_id: str, filename: str):
    if not re.fullmatch(r"[a-f0-9]{16}", bank_id) or Path(filename).name != filename:
        raise HTTPException(404, "رسانه پیدا نشد.")
    root = bank_directories.get(bank_id) or (BANK_DIR / bank_id)
    path = (root / "media" / filename).resolve()
    if not path.is_relative_to((root / "media").resolve()) or not path.is_file():
        raise HTTPException(404, "رسانه پیدا نشد.")
    return FileResponse(path, filename=filename)

def fa_digits(value: str) -> str:
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

def set_paragraph_rtl(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_pr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    p_pr.append(bidi)
    for run in paragraph.runs:
        run.font.name = "Doran"
        run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Doran")

def add_report_paragraph(document, text: str, style: str | None = None):
    paragraph = document.add_paragraph(style=style)
    paragraph.add_run(str(text or ""))
    set_paragraph_rtl(paragraph)
    return paragraph

def add_report_numbered_paragraph(document, number: int, text: str):
    paragraph = document.add_paragraph()
    paragraph.add_run(fa_digits(f"{number:02d}"))
    paragraph.add_run(" | " + str(text or ""))
    set_paragraph_rtl(paragraph)
    return paragraph

def add_report_bullet(document, text: str):
    paragraph = document.add_paragraph()
    p_pr = paragraph._p.get_or_add_pPr()
    num_pr = OxmlElement("w:numPr")
    level = OxmlElement("w:ilvl")
    level.set(qn("w:val"), "0")
    num_id = OxmlElement("w:numId")
    num_id.set(qn("w:val"), "1")
    num_pr.append(level)
    num_pr.append(num_id)
    p_pr.append(num_pr)
    paragraph.add_run(str(text or ""))
    set_paragraph_rtl(paragraph)
    return paragraph

def build_topic_docx(topic: dict, meta: dict, include_all: bool = False) -> bytes:
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    for style_name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3"):
        style = document.styles[style_name]
        style.font.name = "Doran"
        style.font.size = Pt(11 if style_name == "Normal" else 14)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Doran")

    add_report_paragraph(document, "رصدنامه موضوعی")
    add_report_paragraph(document, "شناسه سوژه " + str(topic.get("id", ""))[:8])
    add_report_paragraph(document, datetime.now().strftime("%Y/%m/%d"))
    heading = document.add_heading(topic.get("title") or "سوژه پرتکرار رسانه‌ای", level=1)
    set_paragraph_rtl(heading)

    sources = topic.get("sources") or []
    intro = document.add_heading("مقدمه ای کوتاه از سوژه", level=2)
    set_paragraph_rtl(intro)
    add_report_paragraph(document,
        "این سوژه در بازه " + str(meta.get("start_date", "")) + " تا " + str(meta.get("end_date", "")) +
        " در " + fa_digits(str(topic.get("channel_count", 0))) + " کانال مستقل، " +
        fa_digits(str(topic.get("post_count", 0))) + " بار مشاهده شده است. متن‌های زیر عیناً از پیام‌های کانال‌های ثبت‌شده استخراج شده‌اند؛ این گزارش بازتاب انتشار در همین منابع را نشان می‌دهد.")
    add_report_paragraph(document, topic.get("sample") or "")
    subtitle = document.add_heading("گستره بازتاب رسانه‌ای", level=3)
    set_paragraph_rtl(subtitle)
    add_report_paragraph(document, "منابع مشاهده‌شده: " + "، ".join(x.get("title", "") for x in sources))

    image_count = 0
    media_for_report = topic.get("media") or []
    for media in media_for_report:
        if image_count >= 2 or media.get("type") != "image":
            continue
        post = next((p for p in current_search if media_url_for(p) == media.get("url")), None)
        if post:
            image_path = media_file_for(post)
            if image_path and image_path.is_file():
                try:
                    document.add_picture(str(image_path), width=Inches(4.7))
                    image_count += 1
                except Exception:
                    logging.exception("Could not embed report image: %s", image_path)

    trend = document.add_heading("روند شکل گیری موضوع", level=2)
    set_paragraph_rtl(trend)
    all_items = []
    for source in sources:
        for item in source.get("items", []):
            all_items.append((item.get("published_at") or "", source.get("title") or "", item))
    all_items.sort(key=lambda x:x[0])
    for index, (published, channel_name, item) in enumerate(all_items[:12], start=1):
        try:
            report_tz = timezone(timedelta(minutes=-int(meta.get("tz_offset_minutes", 0) or 0)))
            stamp = datetime.fromisoformat(published.replace("Z", "+00:00")).astimezone(report_tz).strftime("%Y-%m-%d %H:%M")
        except Exception:
            stamp = published
        excerpt = (item.get("text") or "پیام رسانه‌ای بدون متن").strip()
        relation_label = item.get("relation_label") or RELATION_LABELS.get(classify_relation(item.get("text") or ""), "گزارش مستقیم")
        add_report_numbered_paragraph(document, index, stamp + " | " + channel_name + " | " + relation_label + " | " + excerpt[:650])

    voices = document.add_heading("مواضع رسانه‌ها و کانال‌های خبری", level=2)
    set_paragraph_rtl(voices)
    for source in sources:
        source_heading = document.add_heading(source.get("title") or source.get("username") or "کانال", level=3)
        set_paragraph_rtl(source_heading)
        blocks = []
        for item in (source.get("items", []) if include_all else source.get("items", [])[:5]):
            text = (item.get("text") or "پیام رسانه‌ای بدون متن").strip()
            link = item.get("link") or ""
            relation_label = item.get("relation_label") or RELATION_LABELS.get(classify_relation(text), "گزارش مستقیم")
            blocks.append("[" + relation_label + "] " + (text if include_all else text[:1800]) + (("\nپیوند پیام: " + link) if link else ""))
        add_report_paragraph(document, "\n\n".join(blocks) or "متنی برای این منبع ثبت نشده است.")

    buzz = document.add_heading("حواشی و شایعات در فضای مجازی", level=2)
    set_paragraph_rtl(buzz)
    add_report_paragraph(document, "روایت‌ها و برجسته‌سازی‌های رسانه‌ای")
    seen = set()
    for source in sources:
        for item in source.get("items", [])[:3]:
            excerpt = " ".join((item.get("text") or "").split())
            if not excerpt:
                continue
            fingerprint = normalize_text(excerpt)[:180]
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            add_report_bullet(document, (source.get("title") or "کانال") + ": " + excerpt[:700])

    scenarios = document.add_heading("سناریو های احتمالی از ادامه روند سوژه", level=2)
    set_paragraph_rtl(scenarios)
    add_report_paragraph(document, "این بخش برآورد تحلیلی و مشروط است و نباید به‌عنوان خبر یا پیش‌بینی قطعی خوانده شود.")
    add_report_numbered_paragraph(document, 1, "تداوم بازتاب: در صورت انتشار اطلاعات تازه یا واکنش رسمی، موضوع می‌تواند در همان کانال‌ها یا منابع دیگر دوباره برجسته شود.")
    add_report_numbered_paragraph(document, 2, "رقابت روایت‌ها: اگر منابع با ارزیابی‌های متفاوت به موضوع بپردازند، محور اختلاف روایت‌ها ممکن است از اصل رویداد به تفسیر پیامدهای آن منتقل شود.")
    add_report_numbered_paragraph(document, 3, "فروکش بازتاب: اگر خبر تکمیلی یا واکنش تازه‌ای منتشر نشود، احتمال دارد تکرار موضوع در منابع منتخب کاهش یابد.")

    method_text = (
        "روش گردآوری: عبارت یا شرح موضوع واردشده در جست‌وجوی دستی در پیام‌های کانال‌های ثبت‌شده و در بازه زمانی انتخابی بررسی شده است. نتایج به تفکیک خبرگزاری/کانال ارائه شده‌اند و همه پیام‌های منطبق هر منبع در بخش مربوط به همان منبع آمده‌اند. این گزارش بازتاب انتشار در منابع منتخب را نشان می‌دهد و معادل آمار بازدید یا وایرال‌شدن قطعی نیست."
        if include_all else
        "روش گردآوری: پیام‌های کانال‌های ثبت‌شده در بازه انتخابی کاربر. معیار گروه‌بندی، قاب رویداد شامل بازیگرها، کنش، موضوع و نشانه‌های زبانی خبرهای تکمیلی است. برچسب هر پیام نوع بازتاب آن را مشخص می‌کند. این معیار معادل آمار بازدید یا وایرال‌شدن قطعی نیست."
    )
    add_report_paragraph(document, method_text)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()

def build_manual_report_topic() -> dict:
    if search_meta.get("mode") != "keywords" or not current_search:
        raise HTTPException(400, "برای ساخت رصدنامه، ابتدا یک جست‌وجوی دستی دارای نتیجه اجرا کن.")
    sources = build_manual_source_groups(current_search)
    if not sources:
        raise HTTPException(400, "در جست‌وجوی دستی نتیجه‌ای برای گزارش وجود ندارد.")
    source_items = []
    media = []
    for source in sources:
        source_items.append({
            "title": source["title"],
            "username": source.get("username"),
            "post_count": source["post_count"],
            "newest": source["newest"],
            "items": source["items"]
        })
        cover = source.get("cover")
        if cover and cover.get("type") == "image":
            media.append({
                "url": cover["url"], "type": "image",
                "channel": source["title"], "views": cover.get("views", 0),
                "size": cover.get("size", 0), "link": cover.get("link")
            })
    query = str(search_meta.get("query_text") or "جست‌وجوی دستی").strip()
    fingerprint = hashlib.sha1(
        (query + "|" + str(search_meta.get("searched_at") or "")).encode("utf-8")
    ).hexdigest()[:16]
    post_count = sum(source["post_count"] for source in sources)
    return {
        "id": fingerprint,
        "title": query[:220],
        "sample": "پرونده گردآوری‌شده از " + str(len(sources)) +
                  " خبرگزاری و کانال ثبت‌شده، بر اساس نتایج جست‌وجوی دستی.",
        "channel_count": len(sources),
        "post_count": post_count,
        "sources": source_items,
        "media": media
    }


@app.post("/api/manual/report")
def download_manual_report():
    topic = build_manual_report_topic()
    payload = build_topic_docx(topic, search_meta, include_all=True)
    file_name = "Rasadnameh-manual-" + str(topic.get("id", "search"))[:12] + ".docx"
    encoded = quote(file_name)
    return StreamingResponse(
        io.BytesIO(payload),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition":f"attachment; filename={file_name}; filename*=UTF-8''{encoded}"}
    )


@app.post("/api/report")
def download_topic_report(body: ReportRequest):
    topics_now = build_topics(current_search, body.min_channels)
    topic = next((x for x in topics_now if str(x.get("id")) == body.topic_id), None)
    if topic is None:
        raise HTTPException(404, "سوژه انتخاب‌شده دیگر در یافته‌های فعال وجود ندارد؛ جست‌وجو را دوباره اجرا کن.")
    payload = build_topic_docx(topic, search_meta)
    file_name = "Rasadnameh-topic-" + str(topic.get("id", "topic"))[:12] + ".docx"
    encoded = quote(file_name)
    return StreamingResponse(io.BytesIO(payload),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition":f"attachment; filename={file_name}; filename*=UTF-8''{encoded}"})

def self_test():
    initialize_database()
    assert INDEX_FILE.is_file(), f"Missing bundled UI: {INDEX_FILE}"
    assert (STATIC_DIR / "app.js").is_file(), "Missing interactive application script"
    doran_file = STATIC_DIR / "Doran.ttf"
    assert doran_file.is_file() and doran_file.stat().st_size > 10000, "Missing or incomplete Doran font"
    ui_source = INDEX_FILE.read_text(encoding="utf-8")
    assert '/static/app.js' in ui_source and '/static/Doran.ttf' in ui_source, "UI does not reference its bundled JS and Doran font"
    assert 'id="stopSearch"' in ui_source and 'id="coverageModal"' in ui_source, "The stop-search control or source coverage modal is missing"
    assert similarity("گزارش تازه درباره مذاکرات هسته‌ای ایران و آمریکا درباره توافق هسته‌ای منتشر شد",
                      "گزارش جدید درباره مذاکرات هسته‌ای ایران و آمریکا درباره توافق هسته‌ای منتشر شد") > 0.2
    rows=[
      {"text":"گزارش تازه درباره مذاکرات هسته‌ای ایران و آمریکا درباره توافق هسته‌ای منتشر شد","channel_title":"کانال الف","channel_username":"a","published_at":"2026-01-01","media_path":None,"media_type":None},
      {"text":"گزارش جدید درباره مذاکرات هسته‌ای ایران و آمریکا درباره توافق هسته‌ای منتشر شد","channel_title":"کانال ب","channel_username":"b","published_at":"2026-01-02","media_path":None,"media_type":None},
    ]
    groups=build_topics(rows)
    assert groups and groups[0]["channel_count"] == 2
    report_bytes = build_topic_docx(groups[0], {"start_date":"2026-12-01","end_date":"2026-12-13"})
    assert report_bytes.startswith(b"PK")
    with zipfile.ZipFile(io.BytesIO(report_bytes)) as report_zip:
        report_xml = report_zip.read("word/document.xml").decode("utf-8")
        assert "روند شکل گیری موضوع" in report_xml
        assert "مواضع رسانه‌ها و کانال‌های خبری" in report_xml
    probe=b"otagh-rasad-dpapi-check"
    assert dpapi_transform(dpapi_transform(probe,True),False) == probe
    with db() as con:
        assert con.execute("SELECT COUNT(*) FROM channels").fetchone()[0] >= 0
    print("SELF-TEST OK")

if __name__ == "__main__":
    USER_DIR.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(filename=USER_DIR/"app.log",level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s",encoding="utf-8")
    if "--self-test" in sys.argv:
        self_test()
        raise SystemExit(0)
    import uvicorn
    if os.environ.get("OTAGH_NO_BROWSER") != "1":
        threading.Timer(1.8,lambda:webbrowser.open("http://127.0.0.1:8765")).start()
    uvicorn.run(app,host="127.0.0.1",port=8765,log_level="info")
