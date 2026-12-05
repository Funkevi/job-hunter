"""Runs every source, filters for relevant jobs, extracts tech stacks and stores them."""
import asyncio
import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone

import httpx

from . import config, db
from .filters import classify_level, classify_region, classify_role, clean_title, SENIOR_TITLE
from .skills import extract_skills, match_score
from .sources import SOURCES
from .sources.base import FetchContext, RawJob
from .textutil import fix_mojibake, now_iso

log = logging.getLogger("fetcher")
_running = asyncio.Lock()


def load_companies() -> dict:
    with open(config.COMPANIES_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_companies(data: dict):
    with open(config.COMPANIES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def prefilter(title: str, location: str, is_remote: bool | None) -> bool:
    """Cheap check on title + location before we bother with descriptions."""
    if not classify_role(title) or SENIOR_TITLE.search(clean_title(title)):
        return False
    return classify_region(location, is_remote) is not None


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def is_running() -> bool:
    return _running.locked()


async def run_fetch(only: list[str] | None = None) -> dict:
    if _running.locked():
        return {"status": "already_running"}
    async with _running:
        return await _run_fetch(only)


async def _run_fetch(only: list[str] | None) -> dict:
    started = time.time()
    db.kv_set("fetch_progress", {"running": True, "started": now_iso()})
    companies = load_companies()
    my_skills = db.kv_get("profile", {}).get("skills", [])
    headers = {"User-Agent": config.USER_AGENT, "Accept": "application/json, text/xml, */*"}
    per_source: dict[str, dict] = {}

    async with httpx.AsyncClient(timeout=25, headers=headers, follow_redirects=True) as client:
        async def run_one(name, fn):
            ctx = FetchContext(client=client, companies=companies, queries=config.SEARCH_QUERIES, prefilter=prefilter)
            t0 = time.time()
            try:
                jobs = await fn(ctx)
            except Exception as e:  # a broken source must never kill the whole run
                log.exception("source %s failed", name)
                ctx.error(name, e)
                jobs = []
            per_source[name] = {"fetched": len(jobs), "errors": ctx.errors[:50], "error_count": len(ctx.errors),
                                "seconds": round(time.time() - t0, 1)}
            # Store right away so fast sources show up while slow ones are still running.
            return len(jobs), await asyncio.to_thread(store_jobs, jobs, my_skills, per_source)

        names = [n for n in SOURCES if not only or n in only]
        results = await asyncio.gather(*(run_one(n, SOURCES[n][0]) for n in names))

    totals = {"new": 0, "updated": 0, "filtered_out": 0, "removed_stale": 0}
    for _, st in results:
        for k in totals:
            totals[k] += st[k]
    summary = {
        "finished": now_iso(),
        "seconds": round(time.time() - started, 1),
        "raw_jobs": sum(n for n, _ in results),
        **totals,
        "sources": per_source,
    }
    db.kv_set("last_fetch", summary)
    db.kv_set("fetch_progress", {"running": False})
    log.info("fetch done: %s new, %s updated in %ss", totals["new"], totals["updated"], summary["seconds"])
    return summary


def store_jobs(raw: list[RawJob], my_skills: list[str], per_source: dict) -> dict:
    now = now_iso()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=config.MAX_AGE_DAYS)).isoformat()
    new = updated = rejected = 0
    with db.get_conn() as conn:
        for j in raw:
            if not j.url or not j.title:
                continue
            j.title, j.company, j.description = fix_mojibake(j.title), fix_mojibake(j.company), fix_mojibake(j.description)
            if j.posted_at and j.posted_at < cutoff:
                rejected += 1
                continue
            region = classify_region(j.location, j.is_remote, j.location_extra)
            cats = classify_role(j.title)
            level = classify_level(j.title, j.description, config.MAX_YEARS_EXPERIENCE)
            if not region or not cats or not level:
                rejected += 1
                continue
            stack = extract_skills(f"{j.title}\n{j.description}")
            score = match_score(stack, my_skills)
            dkey = f"{_norm(j.company)}|{_norm(j.title)}|{region}"

            existing = conn.execute("SELECT id FROM jobs WHERE id=?", (j.external_id,)).fetchone()
            if not existing:
                dup = conn.execute("SELECT id FROM jobs WHERE dedupe_key=?", (dkey,)).fetchone()
                if dup:  # same job seen via another source — just keep it alive
                    conn.execute("UPDATE jobs SET last_seen=? WHERE id=?", (now, dup["id"]))
                    continue
            vals = dict(
                id=j.external_id, source=j.source, company=j.company, title=j.title, location=j.location,
                region=region, categories=json.dumps(cats), level=level, description=j.description,
                tech_stack=json.dumps(stack), url=j.url, posted_at=j.posted_at, first_seen=now, last_seen=now,
                match_score=score, dedupe_key=dkey,
            )
            if existing:
                conn.execute(
                    """UPDATE jobs SET company=:company, title=:title, location=:location, region=:region,
                       categories=:categories, level=:level, description=:description, tech_stack=:tech_stack,
                       url=:url, posted_at=COALESCE(:posted_at, posted_at), last_seen=:last_seen,
                       match_score=:match_score WHERE id=:id""",
                    vals,
                )
                updated += 1
            else:
                conn.execute(
                    f"INSERT INTO jobs ({', '.join(vals)}) VALUES ({', '.join(':' + k for k in vals)})", vals
                )
                new += 1
                src = j.source.split(" (")[0]
                if src in per_source:
                    per_source[src]["new"] = per_source[src].get("new", 0) + 1        # Untouched listings that disappeared from their source for 2+ weeks are removed.
        stale = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
        removed = conn.execute("DELETE FROM jobs WHERE status='new' AND last_seen < ?", (stale,)).rowcount
    return {"new": new, "updated": updated, "filtered_out": rejected, "removed_stale": removed}


def rescore_all():
    """Recompute match scores after the user's skills change."""
    my_skills = db.kv_get("profile", {}).get("skills", [])
    with db.get_conn() as conn:
        rows = conn.execute("SELECT id, tech_stack FROM jobs").fetchall()
        for r in rows:
            conn.execute(
                "UPDATE jobs SET match_score=? WHERE id=?",
                (match_score(json.loads(r["tech_stack"] or "[]"), my_skills), r["id"]),
            )
