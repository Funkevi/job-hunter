"""App configuration. Values come from environment variables / the .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
ENV_FILE = ROOT_DIR / ".env"
load_dotenv(ENV_FILE)

DB_PATH = Path(os.getenv("DB_PATH", BACKEND_DIR / "data" / "jobs.db"))
COMPANIES_FILE = BACKEND_DIR / "config" / "companies.json"
FRONTEND_DIR = ROOT_DIR / "frontend"

# How often the background scheduler fetches jobs.
REFRESH_HOURS = float(os.getenv("REFRESH_HOURS", "4"))

# Optional API keys (sources are skipped when keys are missing).
ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")
# JSearch free tier is ~200 requests/month, so it runs at most once per this many hours.
JSEARCH_MIN_HOURS = float(os.getenv("JSEARCH_MIN_HOURS", "24"))

# Search terms used by sources that need a query (aggregators, Workday).
SEARCH_QUERIES = [
    q.strip()
    for q in os.getenv(
        "SEARCH_QUERIES",
        "AI engineer,machine learning engineer,data scientist,data analyst,"
        "software engineer intern,software developer fresher,backend developer,"
        "frontend developer,full stack developer,devops engineer,cloud engineer,"
        "QA engineer,SDET,python developer",
    ).split(",")
    if q.strip()
]

# Drop jobs whose description asks for at least this many years of experience.
MAX_YEARS_EXPERIENCE = int(os.getenv("MAX_YEARS_EXPERIENCE", "2"))

# Drop jobs older than this many days.
MAX_AGE_DAYS = int(os.getenv("MAX_AGE_DAYS", "45"))

USER_AGENT = "JobHunter/1.0 (personal job tracker)"


# Settings that can be changed from the dashboard (written back to .env).
EDITABLE_KEYS = ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "RAPIDAPI_KEY")


def save_env(updates: dict[str, str]) -> None:
    """Write KEY=value pairs into .env (creating it from .env.example if needed) and apply them live."""
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    elif (ROOT_DIR / ".env.example").exists():
        lines = (ROOT_DIR / ".env.example").read_text(encoding="utf-8").splitlines()
    else:
        lines = []
    pending = dict(updates)
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if "=" in line and not line.lstrip().startswith("#") and key in pending:
            lines[i] = f"{key}={pending.pop(key)}"
    lines += [f"{k}={v}" for k, v in pending.items()]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for k, v in updates.items():
        os.environ[k] = v
        globals()[k] = v
