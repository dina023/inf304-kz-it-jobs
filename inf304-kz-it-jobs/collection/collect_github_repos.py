"""GitHub collector (second source). Safe to stop and run again: it resumes.
Saves only city and programming language: no names, usernames, IDs or links.
Needs the GITHUB_TOKEN environment variable."""
import hashlib, hmac, os, re, secrets, time
import random
import pandas as pd
import requests

RAW = "data/raw/github_repos_raw.csv"
CLEAN = "data/clean/github_city_language_counts.csv"
KEY = "private/key.txt"    # private folder: never submit or upload it
MAX_USERS = 600           # random sample size
DONE = "private/done.txt"  # scrambled codes of finished users, for resuming

CITY_ALIASES = {
    "Almaty": ["Almaty", "Алматы"],
    "Astana": ["Astana", "Nur-Sultan", "Nursultan", "Астана", "Нур-Султан"],
    "Shymkent": ["Shymkent", "Шымкент"],
    "Karaganda": ["Karaganda", "Қарағанды", "Караганда"],
    "Aktobe": ["Aktobe", "Ақтөбе", "Актобе"],
    "Atyrau": ["Atyrau", "Атырау"],
    "Aktau": ["Aktau", "Ақтау"],
    "Pavlodar": ["Pavlodar", "Павлодар"],
    "Kostanay": ["Kostanay", "Қостанай", "Костанай"],
    "Oskemen": ["Oskemen", "Ust-Kamenogorsk", "Өскемен", "Усть-Каменогорск"],
    "Taraz": ["Taraz", "Тараз"],
    "Kyzylorda": ["Kyzylorda", "Қызылорда", "Кызылорда"],
    "Oral": ["Oral", "Uralsk", "Орал", "Уральск"],
    "Petropavl": ["Petropavl", "Petropavlovsk", "Петропавл", "Петропавловск"],
    "Semey": ["Semey", "Семей"],
    "Turkistan": ["Turkistan", "Түркістан", "Туркестан"],
    "Kokshetau": ["Kokshetau", "Көкшетау", "Кокшетау"],
    "Taldykorgan": ["Taldykorgan", "Талдықорған", "Талдыкорган"],
    "Ekibastuz": ["Ekibastuz", "Екібастұз", "Экибастуз"],
    "Zhezkazgan": ["Zhezkazgan", "Жезқазған", "Жезказган"],
}


def identify_city(location):
  """Identify a city from a GitHub profile location."""
  if not isinstance(location, str) or not location.strip():
    return None
  loc = re.sub(r"\s+", " ", location.casefold().replace("-", " ")).strip()
  for city, aliases in CITY_ALIASES.items():
    for alias in aliases:
      alias_norm = re.sub(
          r"\s+", " ", alias.casefold().replace("-", " ")
      ).strip()
      if re.search(r"(?<!\w)" + re.escape(alias_norm) + r"(?!\w)", loc):
        return city
  return None


def gh_get(url, params=None, pause=1):
    for attempt in range(5):
        try:
            r = requests.get(url, headers=HEADERS, params=params, timeout=30)
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
            continue
        time.sleep(pause)
        if r.status_code in (403, 429):
            reset = int(r.headers.get("X-RateLimit-Reset", 0))
            wait = int(r.headers.get("Retry-After", 0)) or max(reset - time.time(), 60)
            print("Rate limit, waiting", int(wait), "seconds")
            time.sleep(wait + 1)
        elif r.status_code >= 500:
            time.sleep(5 * (attempt + 1))
        else:
            r.raise_for_status()
            return r
    raise RuntimeError("Request failed: " + url)


def search_users():
    """Usernames stay in memory only and are never written to disk."""
    names = {}
    aliases = ["Kazakhstan"] + [a for group in CITY_ALIASES.values() for a in group]
    for alias in aliases:
        for page in range(1, 11):  # GitHub returns at most 1,000 results per query
            items = gh_get("https://api.github.com/search/users",
                           {"q": f'location:"{alias}" type:user', "per_page": 100, "page": page},
                           pause=2.5).json()["items"]
            names.update(dict.fromkeys(u["login"] for u in items))
            if len(items) < 100:
                break
    return list(names)


def load_key():
    if not os.path.exists(KEY):
        with open(KEY, "w") as f:
            f.write(secrets.token_hex(32))
    with open(KEY) as f:
        return f.read().encode()


def get_languages(name):
    profile = gh_get(f"https://api.github.com/users/{name}").json()
    city = identify_city(profile.get("location"))
    rows, page = [], 1
    while city:
        repos = gh_get(f"https://api.github.com/users/{name}/repos",
                       {"per_page": 100, "page": page, "type": "owner"}).json()
        rows += [{"city": city, "repo_language": r["language"]}
                 for r in repos if not r["fork"] and r["language"]]
        if len(repos) < 100:
            break
        page += 1
    return rows


def collect(names):
    key = load_key()
    done = set()
    if os.path.exists(DONE):
        with open(DONE) as f:
            done = set(f.read().split())
    print("Users found:", len(names), "| already done:", len(done))
    random.shuffle(names)  # random order, so no city is favoured
    for i, name in enumerate(names, 1):
        if len(done) >= MAX_USERS:
            break
        code = hmac.new(key, name.encode(), hashlib.sha256).hexdigest()
        if code in done:
            continue
        try:
            rows = get_languages(name)
        except Exception as e:
            print("Skipped a user:", type(e).__name__)
            continue
        if rows:
            pd.DataFrame(rows).to_csv(RAW, mode="a", index=False, header=not os.path.exists(RAW))
        with open(DONE, "a") as f:
            f.write(code + "\n")
        done.add(code)
        if len(done) % 100 == 0:
            print("Checked:", len(done))


def build_clean():
    df = pd.read_csv(RAW)
    out = df.groupby(["city", "repo_language"]).size().reset_index(name="repo_count")
    out.to_csv(CLEAN, index=False)
    print("Clean rows:", len(out))


if __name__ == "__main__":
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN first.")
    HEADERS = {"Authorization": f"Bearer {token}", "User-Agent": "INF304-student-project",
               "Accept": "application/vnd.github+json"}
    os.makedirs("data/raw", exist_ok=True)
    os.makedirs("data/clean", exist_ok=True)
    os.makedirs("private", exist_ok=True)
    collect(search_users())
    build_clean()
