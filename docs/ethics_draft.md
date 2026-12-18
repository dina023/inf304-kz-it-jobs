# §7 Ethics and limitations (draft for Rahila, facts from Dina)

## How the data was collected
- Telegram: only **open public channels**, through the official API (Telethon), with a pause of at least 1 second between requests (`DELAY = 1.0`).
- GitHub: official REST API with a personal token that is not in the repository (`GITHUB_TOKEN`, see `.gitignore`).
- Login sessions (`tg_session.session`), keys and `private/` are excluded by `.gitignore` and must not be in the ZIP.

## Personal data
- Phones, e-mails and @usernames are masked in `text_clean` (`[phone]`, `[email]`, `[user]`). The unmasked text exists only in the local SQLite file (`*.db`, ignored by git).
- GitHub: no names, usernames, ids or links are saved. Only city and repository language.
- We report counts and patterns, not quotes that identify a person or a company.
- Kazakhstan law on personal data No. 94-V requires consent for processing personal data, with exceptions. Public job posts contain business contacts, which we masked.

## Limits of the data (checked against the data)
- 9 channels do not represent the whole job market; early years have few posts (80 in 2021, 185 in 2022), so trends before 2024 are weak.
- 1,991 of 7,211 posts (27.6%) have no recognizable city; Almaty and Astana together are 70% of posts.
- GitHub counts **repositories, not developers**; 81.8% of the sample is Almaty and Astana.
- Regex features make errors. Manual check of 30 posts: city 3.3%, level 6.7%, AI 3.3% wrong. Words like "AI" in a company name are counted as AI mentions.
- Level is known for only 1,330 posts (Junior or Senior), so the model uses 18% of the data.
- Jooble (backup) has many remote vacancies and a different structure; it is not merged.

## Where AI tools were used (declare in the report)
- To be filled in by the team: which parts of code or text were written with an AI assistant.
