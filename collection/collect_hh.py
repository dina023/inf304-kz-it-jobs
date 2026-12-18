"""
collect_hh.py  -  hh.kz (api.hh.ru) арқылы Қазақстандағы IT вакансияларды жинау.

Іске қосу:
    pip install requests pandas
    python collection/collect_hh.py

Нәтиже:
    data/raw/vacancies.db            (SQLite, шикі дерек)
    data/raw/hh_vacancies_raw.csv    (сол дерек CSV түрінде)

Скрипт тоқтап қалса, қайта іске қос: бұрын жиналған вакансиялар қайталанбайды.
"""
import os
import re
import json
import time
import sqlite3
import requests
import pandas as pd

# ======================= БАПТАУЛАР =======================
CONTACT = "zhumataydina@gmail.com"   # User-Agent ішіне қойылады
HH_TOKEN = os.environ.get("HH_TOKEN", "")  # қажет болса ғана (403 берсе)
AREA = 40            # 40 = Қазақстан
PERIOD = 30          # соңғы 30 күн
TARGET = 2000        # осыншаға жеткенде тоқтайды
FAST_MODE = False    # True = әр вакансияны бөлек ашпайды, іздеу нәтижесіндегі қысқа мәтінді алады
                     # (минутпен жүреді, бірақ key_skills жоқ және мәтін қысқа)
DELAY = 1.0          # сұраныстар арасындағы кідіріс (секунд), 1-ден кем қоймa
QUERIES = [
    "python", "java", "javascript", "typescript", "react", "node.js",
    "c#", ".net", "php", "golang", "kotlin", "android", "ios swift",
    "frontend", "backend", "fullstack", "devops", "data analyst",
    "data scientist", "data engineer", "machine learning", "нейросеть",
    "QA тестировщик", "системный администратор", "1С программист",
    "SQL", "business analyst", "product manager IT", "кибербезопасность",
    "разработчик", "программист", "software engineer", "UI/UX дизайнер",
]
DB_PATH = "data/raw/vacancies.db"
CSV_PATH = "data/raw/hh_vacancies_raw.csv"
# =========================================================

os.makedirs("data/raw", exist_ok=True)

HEADERS = {"User-Agent": f"INF304-student-project/1.0 ({CONTACT})"}
if HH_TOKEN:
    HEADERS["Authorization"] = f"Bearer {HH_TOKEN}"

db = sqlite3.connect(DB_PATH)
db.execute("""CREATE TABLE IF NOT EXISTS vacancies(
    id TEXT PRIMARY KEY,
    name TEXT,
    city TEXT,
    employer TEXT,
    published_at TEXT,
    salary_from REAL,
    salary_to REAL,
    currency TEXT,
    salary_gross INTEGER,
    experience TEXT,
    employment TEXT,
    schedule TEXT,
    key_skills TEXT,
    description TEXT,
    query TEXT,
    url TEXT,
    collected_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
db.commit()


def count_rows():
    return db.execute("SELECT COUNT(*) FROM vacancies").fetchone()[0]


def get(url, params=None, tries=5):
    """GET сұраныс: 429/5xx болса күтіп қайталайды."""
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEADERS, params=params, timeout=30)
        except requests.RequestException as e:
            print("  желі қатесі:", e)
            time.sleep(5 * (i + 1))
            continue
        if r.status_code == 200:
            return r
        if r.status_code in (429, 500, 502, 503, 504):
            wait = 5 * (i + 1)
            print(f"  {r.status_code}, {wait} сек күтемін...")
            time.sleep(wait)
            continue
        if r.status_code in (401, 403):
            print(f"\n!! {r.status_code}: hh авторизацияны талап етіп тұр.")
            print("   dev.hh.ru сайтында тегін қолданба тіркеп, токен ал да,")
            print("   терминалда:  set HH_TOKEN=сенің_токенің  (Windows)")
            print("               export HH_TOKEN=сенің_токенің  (Mac/Linux)")
            print("   сосын скриптті қайта іске қос.")
            raise SystemExit(1)
        print("  күтпеген статус:", r.status_code, r.text[:200])
        return None
    return None


def clean_html(text):
    """Сипаттамадағы HTML тегтерді алып тастау."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def save_vacancy(d, q):
    s = d.get("salary") or {}
    db.execute(
        """INSERT OR IGNORE INTO vacancies
        (id,name,city,employer,published_at,salary_from,salary_to,currency,
         salary_gross,experience,employment,schedule,key_skills,description,query,url)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            d["id"], d.get("name"), (d.get("area") or {}).get("name"),
            (d.get("employer") or {}).get("name"), d.get("published_at"),
            s.get("from"), s.get("to"), s.get("currency"),
            None if s.get("gross") is None else int(s["gross"]),
            (d.get("experience") or {}).get("name"),
            (d.get("employment") or {}).get("name"),
            (d.get("schedule") or {}).get("name"),
            json.dumps([k["name"] for k in d.get("key_skills", [])], ensure_ascii=False),
            clean_html(d.get("description")), q, d.get("alternate_url"),
        ),
    )


def main():
    print(f"Басында базада: {count_rows()} вакансия | мақсат: {TARGET}")
    for q in QUERIES:
        if count_rows() >= TARGET:
            break
        print(f"\n[Сұраныс] {q}")
        for page in range(20):  # hh: page*per_page <= 2000
            r = get("https://api.hh.ru/vacancies", params={
                "text": q, "area": AREA, "period": PERIOD,
                "per_page": 100, "page": page, "order_by": "publication_time"})
            time.sleep(DELAY)
            if r is None:
                break
            data = r.json()
            items = data.get("items", [])
            if not items:
                break
            new = 0
            for it in items:
                if db.execute("SELECT 1 FROM vacancies WHERE id=?", (it["id"],)).fetchone():
                    continue
                if FAST_MODE:
                    sn = it.get("snippet") or {}
                    it["description"] = (sn.get("requirement") or "") + " " + (sn.get("responsibility") or "")
                    it["key_skills"] = []
                    save_vacancy(it, q)
                    new += 1
                    continue
                dr = get(f"https://api.hh.ru/vacancies/{it['id']}")
                time.sleep(DELAY)
                if dr is None:
                    continue
                save_vacancy(dr.json(), q)
                new += 1
            db.commit()
            print(f"  бет {page + 1}: +{new} жаңа | барлығы {count_rows()}")
            if page + 1 >= data.get("pages", 0) or count_rows() >= TARGET:
                break

    df = pd.read_sql("SELECT * FROM vacancies", db)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
    print(f"\nДайын! {len(df)} жол сақталды -> {CSV_PATH}")


if __name__ == "__main__":
    main()
