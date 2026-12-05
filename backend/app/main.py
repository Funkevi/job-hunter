"""FastAPI app: REST API + background scheduler + serves the dashboard."""
import asyncio
import json
import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, db, fetcher
from .resume import skills_from_resume
from .skills import ALL_SKILLS, SKILL_CATEGORY
from .sources import SOURCES
from .textutil import now_iso

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
scheduler = AsyncIOScheduler()

STATUSES = ["new", "saved", "applied", "interview", "offer", "rejected", "hidden"]


def _start_fetch_bg():
    asyncio.create_task(fetcher.run_fetch())


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    scheduler.add_job(fetcher.run_fetch, "interval", hours=config.REFRESH_HOURS, id="fetch", max_instances=1)
    scheduler.start()
    # First launch (or stale data): fetch straight away in the background.
    last = db.kv_get("last_fetch")
    if not last:
        _start_fetch_bg()
    else:
        from datetime import datetime, timezone

        age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(last["finished"])).total_seconds() / 3600
        if age_h > config.REFRESH_HOURS:
            _start_fetch_bg()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="Job Hunter", lifespan=lifespan)


# ---------------- Jobs ----------------
@app.get("/api/jobs")
def list_jobs(
    q: str = "", category: str = "", region: str = "", level: str = "", source: str = "", status: str = "",
    min_match: int = 0, unseen: bool = False, sort: str = "newest", limit: int = 100, offset: int = 0,
):
    where, params = [], []
    if status:
        where.append("status = ?")
        params.append(status)
    else:
        where.append("status != 'hidden'")
    if q:
        for term in q.split():
            where.append("(title LIKE ? OR company LIKE ? OR tech_stack LIKE ? OR description LIKE ?)")
            params += [f"%{term}%"] * 4
    if category:
        where.append("categories LIKE ?")
        params.append(f'%"{category}"%')
    if region:
        where.append("region = ?")
        params.append(region)
    if level:
        where.append("level = ?")
        params.append(level)
    if source:
        where.append("source LIKE ?")
        params.append(f"{source}%")
    if min_match:
        where.append("COALESCE(match_score, 0) >= ?")
        params.append(min_match)
    if unseen:
        where.append("seen = 0")
    order = {
        "newest": "COALESCE(posted_at, first_seen) DESC",
        "match": "COALESCE(match_score, -1) DESC, COALESCE(posted_at, first_seen) DESC",
        "found": "first_seen DESC",
        "company": "company COLLATE NOCASE ASC",
    }.get(sort, "COALESCE(posted_at, first_seen) DESC")
    sql_where = " AND ".join(where) or "1=1"
    with db.get_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM jobs WHERE {sql_where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM jobs WHERE {sql_where} ORDER BY {order} LIMIT ? OFFSET ?", params + [limit, offset]
        ).fetchall()
    return {"total": total, "jobs": [db.row_to_job(r) for r in rows]}


@app.get("/api/jobs/{job_id:path}/detail")
def get_job(job_id: str):
    with db.get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Job not found")
        conn.execute("UPDATE jobs SET seen=1 WHERE id=?", (job_id,))
    job = db.row_to_job(row, full=True)
    job["seen"] = True
    return job


class JobUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None
    seen: bool | None = None


@app.patch("/api/jobs/{job_id:path}")
def update_job(job_id: str, body: JobUpdate):
    sets, params = [], []
    if body.status is not None:
        if body.status not in STATUSES:
            raise HTTPException(400, f"status must be one of {STATUSES}")
        sets.append("status=?")
        params.append(body.status)
    if body.notes is not None:
        sets.append("notes=?")
        params.append(body.notes)
    if body.seen is not None:
        sets.append("seen=?")
        params.append(int(body.seen))
    if not sets:
        return {"ok": True}
    with db.get_conn() as conn:
        n = conn.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE id=?", params + [job_id]).rowcount
    if not n:
        raise HTTPException(404, "Job not found")
    return {"ok": True}


@app.post("/api/jobs/mark-all-seen")
def mark_all_seen():
    with db.get_conn() as conn:
        n = conn.execute("UPDATE jobs SET seen=1 WHERE seen=0").rowcount
    return {"updated": n}


@app.get("/api/stats")
def stats():
    with db.get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM jobs WHERE status!='hidden'").fetchone()[0]
        unseen = conn.execute("SELECT COUNT(*) FROM jobs WHERE seen=0 AND status!='hidden'").fetchone()[0]
        by_status = dict(conn.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status").fetchall())
        by_source = dict(conn.execute(
            "SELECT CASE WHEN source LIKE 'JSearch%' THEN 'JSearch' ELSE source END s, COUNT(*) "
            "FROM jobs WHERE status!='hidden' GROUP BY s").fetchall())
        by_region = dict(conn.execute("SELECT region, COUNT(*) FROM jobs WHERE status!='hidden' GROUP BY region").fetchall())
        by_level = dict(conn.execute("SELECT level, COUNT(*) FROM jobs WHERE status!='hidden' GROUP BY level").fetchall())
        stacks = conn.execute("SELECT tech_stack FROM jobs WHERE status!='hidden'").fetchall()
    skill_counts: dict[str, int] = {}
    for r in stacks:
        for s in json.loads(r[0] or "[]"):
            skill_counts[s] = skill_counts.get(s, 0) + 1
    top_skills = sorted(skill_counts.items(), key=lambda kv: -kv[1])[:25]
    next_run = scheduler.get_job("fetch").next_run_time if scheduler.running and scheduler.get_job("fetch") else None
    return {
        "total": total, "unseen": unseen, "by_status": by_status, "by_source": by_source,
        "by_region": by_region, "by_level": by_level, "top_skills": top_skills,
        "last_fetch": db.kv_get("last_fetch"), "fetching": fetcher.is_running(),
        "next_fetch": next_run.isoformat() if next_run else None, "refresh_hours": config.REFRESH_HOURS,
    }


# ---------------- Fetching ----------------
@app.post("/api/fetch")
async def trigger_fetch():
    if fetcher.is_running():
        return {"status": "already_running"}
    _start_fetch_bg()
    return {"status": "started", "at": now_iso()}


@app.get("/api/sources")
def sources():
    companies = fetcher.load_companies()
    last = (db.kv_get("last_fetch") or {}).get("sources", {})
    out = []
    for name, (_, key) in SOURCES.items():
        enabled = True
        if name == "Adzuna":
            enabled = bool(config.ADZUNA_APP_ID and config.ADZUNA_APP_KEY)
        if name == "JSearch":
            enabled = bool(config.RAPIDAPI_KEY)
        out.append({"name": name, "needs_key": key, "enabled": enabled, "last": last.get(name)})
    return {"sources": out, "companies": companies}


class CompanyIn(BaseModel):
    ats: str          # greenhouse | lever | ashby | smartrecruiters
    slug: str
    name: str


@app.post("/api/companies")
def add_company(c: CompanyIn):
    if c.ats not in ("greenhouse", "lever", "ashby", "smartrecruiters"):
        raise HTTPException(400, "ats must be greenhouse, lever, ashby or smartrecruiters")
    data = fetcher.load_companies()
    data.setdefault(c.ats, {})[c.slug.strip()] = c.name.strip() or c.slug
    fetcher.save_companies(data)
    return {"ok": True}


@app.delete("/api/companies/{ats}/{slug}")
def remove_company(ats: str, slug: str):
    data = fetcher.load_companies()
    if slug in data.get(ats, {}):
        del data[ats][slug]
        fetcher.save_companies(data)
    return {"ok": True}


# ---------------- Profile / skills ----------------
@app.get("/api/profile")
def get_profile():
    return {**db.kv_get("profile", {"skills": []}), "all_skills": ALL_SKILLS, "categories": SKILL_CATEGORY}


class ProfileIn(BaseModel):
    skills: list[str]


@app.put("/api/profile")
def put_profile(p: ProfileIn):
    skills = sorted(set(s.strip() for s in p.skills if s.strip()), key=str.lower)
    profile = db.kv_get("profile", {})
    profile["skills"] = skills
    db.kv_set("profile", profile)
    fetcher.rescore_all()
    return {"skills": skills}


@app.post("/api/profile/resume")
async def upload_resume(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 10 MB)")
    try:
        found = skills_from_resume(file.filename or "resume.txt", data)
    except Exception as e:
        raise HTTPException(400, f"Could not read resume: {e}")
    profile = db.kv_get("profile", {})
    profile["skills"] = sorted(set(profile.get("skills", [])) | set(found), key=str.lower)
    profile["resume_name"] = file.filename
    db.kv_set("profile", profile)
    fetcher.rescore_all()
    return {"found": found, "skills": profile["skills"]}


# ---------------- Frontend ----------------
app.mount("/static", StaticFiles(directory=config.FRONTEND_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(config.FRONTEND_DIR / "index.html")
