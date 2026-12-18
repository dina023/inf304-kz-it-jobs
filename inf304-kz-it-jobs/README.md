# INF304 Final Project: IT jobs in Kazakhstan, skills and AI mentions

**Question:** Which skills do IT jobs in Kazakhstan ask for, and how often is AI mentioned?
Team: Dina, Kamshat, Rahila.

## Data
| Role | Source | Method | Rows |
| --- | --- | --- | --- |
| Main | 9 public Telegram channels | Web API (Telethon) + SQLite | 8,252 raw, 7,211 clean |
| Second source (merged) | GitHub public repositories (city, language only) | Web API (REST) | 7,111 raw, 328 city x language |
| Backup (not merged) | Jooble | Web API | see `data/collection_log.csv` |

`is_generated = 0` for every row (no synthetic data). See `data/data_dictionary.csv` and `data/collection_log.csv`.

## Repository structure
```
collection/            collection scripts (Telegram, GitHub, Jooble; hh.kz script not used)
data/raw/              raw data as collected (Telegram text is already masked: phones, e-mails, @usernames)
data/clean/            main_jobs.csv, skills_long.csv, github_city_language_counts.csv,
                       skill_demand_vs_github.csv, cleaning_log.csv
data/                  data_dictionary.csv, collection_log.csv, manual_check.csv
analysis.ipynb         full pipeline, runs top to bottom: Dina -> Kamshat -> Rahila
analysis_dina.ipynb    Part 1: cleaning, features, wrangling (merge + melt)
kamshat_analysis.ipynb Part 2: functions, NumPy, groupby / pivot / crosstab / transform, model
rahila_analysis.ipynb  Part 3: time series and 8 charts (saved to figures/)
figures/               PNG charts
docs/                  ethics draft, backup source note
```

## How to run
```bash
pip install pandas numpy matplotlib seaborn scikit-learn jupyter
jupyter nbconvert --to notebook --execute analysis.ipynb      # run from the repository root
```
The clean tables are already in `data/clean/`, so `kamshat_analysis.ipynb` and `rahila_analysis.ipynb` also run alone.
To collect again: `collection/collect_telegram.py` needs your own `api_id` / `api_hash`; `collection/collect_github_repos.py` needs `GITHUB_TOKEN`; `collection/collect_jooble.py` needs `JOOBLE_KEY`. Keys, `*.session`, `private/` and `*.db` are in `.gitignore`: never upload them.

## Main results (from the notebooks)
- 7,211 vacancy-like posts; AI is mentioned in 1,507 (20.9%).
- Top skills: SQL 38.0%, Python 25.5%, Git 24.5%, QA 20.7%, Docker 20.1%.
- AI share rose from 16.4% of posts in 2025 to 25.6% in 2026; Senior posts mention AI most (32.3%).
- Junior vs Senior model (logistic regression): accuracy 0.67 vs baseline 0.63, macro-F1 0.66 vs 0.39. Only a modest improvement.

## Contribution table
| Member | Work | Signature |
| --- | --- | --- |
| Dina | Data collection, data dictionary, cleaning, wrangling, final notebook | |
| Kamshat | Aggregation, NumPy, model, Problem / Conclusion / References, report | |
| Rahila | Backup source, time series, charts, ethics, slides | |
