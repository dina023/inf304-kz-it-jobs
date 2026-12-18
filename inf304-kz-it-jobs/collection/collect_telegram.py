"""
collect_telegram.py  -  ашық Telegram арналарынан IT вакансия посттарын жинау (Telethon).

Алдын ала (ноутбукта):
    %pip install telethon nest_asyncio pandas
    my.telegram.org -> "API development tools" -> қолданба жаса -> api_id және api_hash

Іске қосу (ноутбукта):
    %run collection/collect_telegram.py
(терминалда да жұмыс істейді: python3 collection/collect_telegram.py)

Нәтиже:
    data/raw/telegram_posts.db
    data/raw/telegram_posts_raw.csv

ҚАУІПСІЗДІК:
  * api_hash және tg_session.session файлдарын ешкімге көрсетпе, GitHub-қа жүктеме
    (.gitignore-ға қос).
  * Шикі мәтінде телефон/пошта болуы мүмкін. text_clean бағанында олар бүркемеленген,
    талдауды text_clean-мен жаса, шикі мәтінді жарияламa.
"""
import os
import re
import asyncio
import sqlite3
from getpass import getpass

import pandas as pd
from telethon import TelegramClient
from telethon.errors import FloodWaitError

# ======================= БАПТАУЛАР =======================
# Қазақстандағы IT вакансиялар жарияланатын АШЫҚ арналарды жаз: "@арна_аты"
# Мысал форматы: "@some_channel". Арналарды Telegram іздеуінен өзің тауып тексер.
CHANNELS = [
    # "@channel_one",
    # "@channel_two",
]
LIMIT_PER_CHANNEL = 1500   # әр арнадан ең көп пост
DELAY = 1.0                # посттар арасындағы кідіріс (Telethon wait_time)
SESSION = "tg_session"     # кіру сессиясы (құпия файл)
DB_PATH = "data/raw/telegram_posts.db"
CSV_PATH = "data/raw/telegram_posts_raw.csv"
# =========================================================

os.makedirs("data/raw", exist_ok=True)

# Егер скриптте тізім бос болса, ноутбуктағы CHANNELS айнымалысын қолданамыз
if not CHANNELS:
    try:
        from IPython import get_ipython
        _user_ns = get_ipython().user_ns
        if "CHANNELS" in _user_ns:
            CHANNELS = list(_user_ns["CHANNELS"])
    except Exception:
        pass

_api_id = os.environ.get("TG_API_ID") or input("api_id (қысқа САН, мысалы 1234567): ").strip()
if not _api_id.isdigit():
    raise SystemExit("api_id тек сандардан тұруы керек. Мүмкін api_hash-ты api_id орнына енгіздің. "
                     "Қайта іске қос: алдымен САН (api_id), сосын ұзын жол (api_hash).")
API_ID = int(_api_id)
API_HASH = os.environ.get("TG_API_HASH") or getpass("api_hash: ").strip()

db = sqlite3.connect(DB_PATH)
db.execute("""CREATE TABLE IF NOT EXISTS posts(
    id TEXT PRIMARY KEY,
    channel TEXT,
    message_id INTEGER,
    date TEXT,
    text TEXT,
    text_clean TEXT,
    views INTEGER,
    forwards INTEGER,
    reactions INTEGER,
    has_media INTEGER,
    collected_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
db.commit()

PHONE_RE = re.compile(r"\+?\d[\d\-\s\(\)]{8,}\d")
EMAIL_RE = re.compile(r"[\w\.\-+]+@[\w\-]+\.[\w\.\-]+")
MENTION_RE = re.compile(r"(?<!\w)@\w{3,}")


def mask_personal(text):
    """Телефон, пошта және @username-дарды бүркемелеу (жеке дерек)."""
    text = EMAIL_RE.sub("[email]", text)
    text = PHONE_RE.sub("[phone]", text)
    text = MENTION_RE.sub("[user]", text)
    return text


def count_rows():
    return db.execute("SELECT COUNT(*) FROM posts").fetchone()[0]


async def collect_channel(client, ch):
    new = 0
    try:
        async for msg in client.iter_messages(ch, limit=LIMIT_PER_CHANNEL, wait_time=DELAY):
            text = msg.message or ""
            if not text.strip():
                continue
            reactions = None
            if getattr(msg, "reactions", None) and msg.reactions.results:
                reactions = sum(r.count for r in msg.reactions.results)
            cur = db.execute(
                """INSERT OR IGNORE INTO posts
                (id,channel,message_id,date,text,text_clean,views,forwards,reactions,has_media)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (f"{ch}_{msg.id}", ch, msg.id, msg.date.isoformat(), text,
                 mask_personal(text), msg.views, msg.forwards, reactions,
                 int(msg.media is not None)))
            new += cur.rowcount
            if new and new % 200 == 0:
                db.commit()
                print(f"  {ch}: +{new} жаңа...")
    except FloodWaitError as e:
        print(f"  Telegram шектеді: {e.seconds} сек күтемін...")
        await asyncio.sleep(e.seconds + 1)
    except Exception as e:
        print(f"  {ch}: қате -> {type(e).__name__}: {e}")
    db.commit()
    return new


async def main():
    if not CHANNELS:
        print("CHANNELS тізімі бос. Файлдың жоғарғы жағына арна атауларын жаз.")
        return
    # Бірінші рет іске қосқанда телефон нөмірің мен Telegram-ға келген кодты сұрайды.
    async with TelegramClient(SESSION, API_ID, API_HASH) as client:
        for ch in CHANNELS:
            print(f"\n[Арна] {ch}")
            n = await collect_channel(client, ch)
            print(f"  {ch}: +{n} жаңа | барлығы {count_rows()}")


def export():
    df = pd.read_sql("SELECT * FROM posts", db)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
    print(f"\nСақталды: {len(df)} жол -> {CSV_PATH}")


if __name__ == "__main__":
    try:
        # Jupyter ішінде event loop бұрыннан жұмыс істеп тұрады, сондықтан nest_asyncio қажет
        import nest_asyncio
        nest_asyncio.apply()
    except ImportError:
        pass
    try:
        asyncio.run(main())
    finally:
        export()
