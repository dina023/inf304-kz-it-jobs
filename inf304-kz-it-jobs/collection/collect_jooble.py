"""
collect_jooble.py  -  Jooble API арқылы Қазақстандағы IT вакансияларды жинау.

Іске қосу (ноутбукта):   %run collection/collect_jooble.py
Іске қосу (терминалда):  python collection/collect_jooble.py

Кілтті сұрайды (экранда көрінбейді). Кілтті файлға жазба, GitHub-қа жүктеме.

Нәтиже:
    data/raw/jooble_vacancies.db     (SQLite, шикі дерек)
    data/raw/jooble_vacancies_raw.csv

Үзіліп қалса, қайта іске қос: қайталанбай жалғасады.
"""
import os
import time
import sqlite3
import requests
import pandas as pd
from getpass import getpass

# ======================= БАПТАУЛАР =======================
TARGET = 2000
DELAY = 1.0                # сұраныстар арасында кемінде 1 секунд
MAX_PAGES = 10             # бір сұранысқа ең көп бет
MAX_REQUESTS = 300         # кілтті сақтау үшін жалпы сұраныс шегі
RESULTS_ON_PAGE = 100      # егер API қабылдамаса, өзі әдепкі санды береді
LOCATIONS = ["Kazakhstan"] # қала бойынша қайталамаймыз, ол сұранысты ысырап етеді
QUERIES = [
    "python developer", "java developer", "javascript developer", "react",
    "frontend developer", "backend developer", "full stack developer",
    "devops", "data analyst", "data scientist", "data engineer",
    "machine learning", "AI engineer", "QA engineer", "software engineer",
    "system administrator", "1C programmer", ".NET developer", "c# developer",
    "php developer", "android developer", "ios developer", "golang developer",
    "business analyst", "cybersecurity", "программист", "разработчик",
    "тестировщик", "аналитик данных", "системный администратор",
]
DB_PATH = "data/raw/jooble_vacancies.db"
CSV_PATH = "data/raw/jooble_vacancies_raw.csv"
# =========================================================

os.makedirs("data/raw", exist_ok=True)

KEY = os.environ.get("JOOBLE_KEY") or getpass("Jooble API key: ")
HOST = "https://kz.jooble.org"   # кілт қай сайттан алынса, сол хост (kz.jooble.org/api/about)
URL = f"{HOST}/api/{KEY}"
HEADERS = {"Content-Type": "application/json",
           "User-Agent": "INF304-student-project/1.0"}

db = sqlite3.connect(DB_PATH)
db.execute("""CREATE TABLE IF NOT EXISTS vacancies(
    id TEXT PRIMARY KEY,
    title TEXT,
    location TEXT,
    company TEXT,
    salary TEXT,
    type TEXT,
    source TEXT,
    snippet TEXT,
    updated TEXT,
    link TEXT,
    query TEXT,
    search_location TEXT,
    collected_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
db.commit()


def count_rows():
    return db.execute("SELECT COUNT(*) FROM vacancies").fetchone()[0]


def post(body, tries=4):
    """POST сұраныс. Қате хабарламада кілт шықпауы үшін URL-ды басып шығармаймыз."""
    global REQ
    if REQ >= MAX_REQUESTS:
        raise SystemExit(f"Сұраныс шегіне жеттім ({MAX_REQUESTS}). Тоқтадым.")
    REQ += 1
    for i in range(tries):
        try:
            r = requests.post(URL, json=body, headers=HEADERS, timeout=30)
        except requests.RequestException:
            print("  желі қатесі, қайталаймын...")
            time.sleep(5 * (i + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503, 504):
            wait = 5 * (i + 1)
            print(f"  статус {r.status_code}, {wait} сек күтемін...")
            time.sleep(wait)
            continue
        if r.status_code in (401, 403, 404):
            print(f"\n!! статус {r.status_code}: кілт дұрыс емес немесе белсенді емес.")
            print("   Кілтті поштадан қайта көшіріп көр (бос орынсыз).")
            raise SystemExit(1)
        print("  күтпеген статус:", r.status_code)
        return None
    return None


def main():
    # Алдымен тест: Қазақстан бойынша жұмыс істей ме?
    test = post({"keywords": "python", "location": "Kazakhstan", "page": 1})
    time.sleep(DELAY)
    if test is None:
        print("Тест сұранысы жауап бермеді.")
        return
    print("ТЕСТ: 'python' + Kazakhstan -> барлығы (totalCount):", test.get("totalCount"))
    if not test.get("jobs"):
        print("Қазақстан үшін нәтиже жоқ. Мұны маған жаз, басқа жолды қараймыз.")
        return

    print(f"Басында базада: {count_rows()} | мақсат: {TARGET}\n")
    for q in QUERIES:
        for loc in LOCATIONS:
            if count_rows() >= TARGET:
                break
            for page in range(1, MAX_PAGES + 1):
                data = post({"keywords": q, "location": loc, "page": page,
                             "ResultOnPage": RESULTS_ON_PAGE})
                time.sleep(DELAY)
                jobs = (data or {}).get("jobs") or []
                if not jobs:
                    break
                new = 0
                for j in jobs:
                    jid = str(j.get("id") or j.get("link"))
                    cur = db.execute(
                        """INSERT OR IGNORE INTO vacancies
                        (id,title,location,company,salary,type,source,snippet,updated,link,query,search_location)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (jid, j.get("title"), j.get("location"), j.get("company"),
                         j.get("salary"), j.get("type"), j.get("source"),
                         j.get("snippet"), j.get("updated"), j.get("link"), q, loc))
                    new += cur.rowcount
                db.commit()
                print(f"[{q} | {loc}] бет {page}: +{new} жаңа | барлығы {count_rows()}")
                if new == 0 and page > 3:
                    break  # жаңа жол шықпай қалса, келесі сұранысқа өту
                if count_rows() >= TARGET:
                    break
        if count_rows() >= TARGET:
            break



def export():
    df = pd.read_sql("SELECT * FROM vacancies", db)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
    print(f"\nСақталды: {len(df)} жол -> {CSV_PATH} | жасалған сұраныс: {REQ}")


REQ = 0

if __name__ == "__main__":
    try:
        main()
    finally:
        export()
