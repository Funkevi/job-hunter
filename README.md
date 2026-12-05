# 🎯 Job Hunter

A local job aggregator for **AI / ML, Software, Data, DevOps/Cloud and QA** roles at **fresher / intern**
level in **India and remote**. It pulls jobs from company career sites and job boards every few hours,
extracts each job's **tech stack**, scores it against **your skills**, and tracks your applications.
You apply yourself with one click on the job's real apply link.

## Run it

```powershell
cd "D:\Claude projects\job-hunter"
.\start.ps1
```

It opens http://localhost:8000. On first launch it fetches jobs straight away, which takes 1–4 minutes.
After that it refreshes every `REFRESH_HOURS` while the app is running.

## Features

- **Jobs tab**: search and filter by role, India/Remote, level, source, status and minimum match %.
  Each card shows the title, company, location, tech stack (skills you already have are green), match % and
  posting age. New jobs are marked with a blue dot. Click a card for the full description, the
  **Open & apply** link, a status picker and notes.
- **Tracker tab**: a board with Saved → Applied → Interview → Offer / Rejected columns.
- **My Skills tab**: upload your resume (PDF/DOCX/TXT) to auto-detect skills, or pick them from about 200 technologies.
  Match % is the share of a job's required technologies that you have.
- **Sources tab**: per-source results and errors from the last run. You can also add or remove companies here.

## Where jobs come from

| Source | What | Key needed |
|---|---|---|
| Greenhouse, Lever, Ashby, SmartRecruiters | Company career pages (Stripe, OpenAI, Databricks, Meesho, Paytm, Zeta, Freshworks, Bosch, …) | No |
| Workday | Big-company career sites (NVIDIA, Adobe, Salesforce, Intel, …). Rate-limited, so best effort | No |
| RemoteOK, Remotive, We Work Remotely, Himalayas, Jobicy | Remote job boards (only "worldwide / Asia / APAC" jobs are kept) | No |
| Adzuna | Indian job market aggregator | Free key |
| JSearch (RapidAPI) | Google Jobs results, which include LinkedIn, Naukri, Indeed and Glassdoor postings | Free key |

To enable Adzuna or JSearch, open the **Sources** tab and use the **API keys** section. Each card links to the free sign-up page and says where to find the key. Click **Save & test**: the key is checked against the provider, saved to your local `.env` only if it works, and a fetch starts straight away. You can also put the keys in `.env` by hand; see `.env.example`.

- **Adzuna:** sign up at https://developer.adzuna.com/signup, then copy the *Application ID* and *Application Key* from *Dashboard → API Access Details*.
- **JSearch:** sign up on RapidAPI, open https://rapidapi.com/letscrawl/api/jsearch, subscribe to the free *Basic* plan and copy your `X-RapidAPI-Key`.

LinkedIn, Naukri and Indeed aren't scraped directly. They forbid it, block bots and can ban your account.
JSearch and Adzuna surface most of those listings legally.

### Adding companies

Find the company's careers page. If its URL looks like one of these, add the slug in the **Sources** tab:

- `boards.greenhouse.io/<slug>` or `job-boards.greenhouse.io/<slug>` → greenhouse
- `jobs.lever.co/<slug>` → lever
- `jobs.ashbyhq.com/<slug>` → ashby
- `jobs.smartrecruiters.com/<slug>` → smartrecruiters

Workday companies (`<tenant>.wdN.myworkdayjobs.com/<site>`) go in `backend/config/companies.json`.

## How filtering works (`backend/app/filters.py`)

- **Role**: the title must look like an AI/ML, software, data, DevOps/cloud or QA role. Sales, hardware and support roles are excluded.
- **Level**: titles with Senior, Lead, Staff, II/III, Manager and similar are dropped. Descriptions that ask for more than
  `MAX_YEARS_EXPERIENCE` years are dropped. The rest are labelled Intern, Fresher, Junior or Unspecified.
- **Location**: Indian cities are kept, plus remote jobs open worldwide, in APAC, in Asia or in India. "Remote – US only" is dropped.

## Project layout

```
backend/app/main.py        FastAPI API + scheduler + serves the dashboard
backend/app/fetcher.py     runs sources, filters, dedupes, stores in SQLite
backend/app/sources/       one fetcher per job source
backend/app/skills.py      tech-stack dictionary + match score
backend/app/filters.py     role / level / location rules
backend/config/companies.json   companies to watch
frontend/                  React dashboard (no build step)
```
