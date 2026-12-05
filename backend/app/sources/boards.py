"""Remote job boards and job aggregator APIs."""
import asyncio
import time
import xml.etree.ElementTree as ET

from .. import config, db
from ..textutil import html_to_text, to_iso
from .base import FetchContext, RawJob, gather_lists


# ---------------- RemoteOK ----------------
async def remoteok(ctx: FetchContext) -> list[RawJob]:
    try:
        data = await ctx.get_json("https://remoteok.com/api")
    except Exception as e:
        ctx.error("RemoteOK", e)
        return []
    out = []
    for j in data:
        if not isinstance(j, dict) or "position" not in j:
            continue
        loc = j.get("location") or "Remote"
        if not ctx.prefilter(j["position"], loc, True):
            continue
        out.append(RawJob(
            source="RemoteOK", external_id=f"rok-{j.get('id')}", company=j.get("company", ""),
            title=j["position"], location=loc, url=j.get("url") or j.get("apply_url", ""),
            description=html_to_text(j.get("description")) + ("\n\nTags: " + ", ".join(j.get("tags") or [])),
            posted_at=to_iso(j.get("date") or j.get("epoch")), is_remote=True, location_extra=loc,
        ))
    return out


# ---------------- Remotive ----------------
async def remotive(ctx: FetchContext) -> list[RawJob]:
    # Remotive asks clients to call at most a few times a day; one call returns all listings.
    try:
        data = await ctx.get_json("https://remotive.com/api/remote-jobs")
    except Exception as e:
        ctx.error("Remotive", e)
        return []
    out = []
    for j in data.get("jobs", []):
        loc = j.get("candidate_required_location") or "Remote"
        if not ctx.prefilter(j.get("title", ""), loc, True):
            continue
        out.append(RawJob(
            source="Remotive", external_id=f"rmt-{j.get('id')}", company=j.get("company_name", ""),
            title=j.get("title", ""), location=f"Remote ({loc})", url=j.get("url", ""),
            description=html_to_text(j.get("description")), posted_at=to_iso(j.get("publication_date")),
            is_remote=True, location_extra=loc,
        ))
    return out


# ---------------- We Work Remotely (RSS) ----------------
WWR_FEEDS = [
    "remote-programming-jobs", "remote-back-end-programming-jobs", "remote-front-end-programming-jobs",
    "remote-full-stack-programming-jobs", "remote-devops-sysadmin-jobs",
]


async def _wwr_feed(ctx: FetchContext, feed: str) -> list[RawJob]:
    try:
        xml = await ctx.get_text(f"https://weworkremotely.com/categories/{feed}.rss")
        root = ET.fromstring(xml)
    except Exception as e:
        ctx.error(f"WeWorkRemotely/{feed}", e)
        return []
    out = []
    for item in root.iter("item"):
        raw_title = item.findtext("title") or ""
        company, _, title = raw_title.partition(":")
        if not title:
            company, title = "", raw_title
        region = item.findtext("region") or "Anywhere in the World"
        if not ctx.prefilter(title.strip(), region, True):
            continue
        link = item.findtext("link") or ""
        out.append(RawJob(
            source="WeWorkRemotely", external_id=f"wwr-{link}", company=company.strip(), title=title.strip(),
            location=f"Remote ({region})", url=link, description=html_to_text(item.findtext("description")),
            posted_at=to_iso(item.findtext("pubDate")), is_remote=True, location_extra=region,
        ))
    return out


async def weworkremotely(ctx: FetchContext) -> list[RawJob]:
    return await gather_lists(_wwr_feed(ctx, f) for f in WWR_FEEDS)


# ---------------- Himalayas ----------------
async def himalayas(ctx: FetchContext) -> list[RawJob]:
    out = []
    try:
        for offset in range(0, 400, 20):
            data = await ctx.get_json("https://himalayas.app/jobs/api", params={"limit": 20, "offset": offset})
            jobs = data.get("jobs", [])
            for j in jobs:
                restr = ", ".join(j.get("locationRestrictions") or []) or "Worldwide"
                if not ctx.prefilter(j.get("title", ""), restr, True):
                    continue
                out.append(RawJob(
                    source="Himalayas", external_id=f"hml-{j.get('guid') or j.get('applicationLink')}",
                    company=j.get("companyName", ""), title=j.get("title", ""), location=f"Remote ({restr})",
                    url=j.get("applicationLink") or j.get("guid", ""), description=html_to_text(j.get("description")),
                    posted_at=to_iso(j.get("pubDate")), is_remote=True, location_extra=restr,
                ))
            if len(jobs) < 20:
                break
    except Exception as e:
        ctx.error("Himalayas", e)
    return out


# ---------------- Jobicy ----------------
JOBICY_TAGS = ["python", "machine-learning", "ai", "data", "devops", "qa", "react", "java", "javascript", "dev"]


async def _jobicy_tag(ctx: FetchContext, tag: str) -> list[RawJob]:
    try:
        data = await ctx.get_json("https://jobicy.com/api/v2/remote-jobs", params={"count": 50, "tag": tag})
    except Exception as e:
        ctx.error(f"Jobicy/{tag}", e)
        return []
    out = []
    for j in data.get("jobs", []):
        geo = j.get("jobGeo") or "Anywhere"
        if not ctx.prefilter(j.get("jobTitle", ""), geo, True):
            continue
        out.append(RawJob(
            source="Jobicy", external_id=f"jcy-{j.get('id')}", company=j.get("companyName", ""),
            title=html_to_text(j.get("jobTitle", "")), location=f"Remote ({geo})", url=j.get("url", ""),
            description=html_to_text(j.get("jobDescription")), posted_at=to_iso(j.get("pubDate")),
            is_remote=True, location_extra=geo,
        ))
    return out


async def jobicy(ctx: FetchContext) -> list[RawJob]:
    # Jobicy rate-limits parallel calls, so tags are fetched one at a time.
    out = []
    for t in JOBICY_TAGS:
        out.extend(await _jobicy_tag(ctx, t))
        await asyncio.sleep(1.5)
    return out


# ---------------- Adzuna (India) — needs free API key ----------------
async def _adzuna_query(ctx: FetchContext, q: str) -> list[RawJob]:
    try:
        data = await ctx.get_json(
            "https://api.adzuna.com/v1/api/jobs/in/search/1",
            params={
                "app_id": config.ADZUNA_APP_ID, "app_key": config.ADZUNA_APP_KEY, "what": q,
                "results_per_page": 50, "max_days_old": 30, "content-type": "application/json",
            },
        )
    except Exception as e:
        ctx.error(f"Adzuna/{q}", e)
        return []
    out = []
    for j in data.get("results", []):
        loc = (j.get("location") or {}).get("display_name", "India")
        if "india" not in loc.lower():
            loc += ", India"
        if not ctx.prefilter(j.get("title", ""), loc, None):
            continue
        out.append(RawJob(
            source="Adzuna", external_id=f"adz-{j.get('id')}", company=(j.get("company") or {}).get("display_name", ""),
            title=html_to_text(j.get("title")), location=loc, url=j.get("redirect_url", ""),
            description=html_to_text(j.get("description")) + "\n\n(Snippet only — open the link for the full description.)",
            posted_at=to_iso(j.get("created")),
        ))
    return out


async def adzuna(ctx: FetchContext) -> list[RawJob]:
    if not (config.ADZUNA_APP_ID and config.ADZUNA_APP_KEY):
        return []
    return await gather_lists(_adzuna_query(ctx, q) for q in ctx.queries)


# ---------------- JSearch (Google Jobs via RapidAPI) — needs API key ----------------
JSEARCH_QUERIES = [
    "AI engineer fresher in India", "machine learning intern in India", "software engineer fresher in India",
    "data analyst fresher in India", "devops engineer fresher in India",
]


async def _jsearch_query(ctx: FetchContext, q: str) -> list[RawJob]:
    try:
        data = await ctx.get_json(
            "https://jsearch.p.rapidapi.com/search",
            params={"query": q, "page": 1, "num_pages": 1, "country": "in", "date_posted": "week"},
            headers={"X-RapidAPI-Key": config.RAPIDAPI_KEY, "X-RapidAPI-Host": "jsearch.p.rapidapi.com"},
        )
    except Exception as e:
        ctx.error(f"JSearch/{q}", e)
        return []
    out = []
    for j in data.get("data", []):
        loc = ", ".join(x for x in [j.get("job_city"), j.get("job_state"), j.get("job_country")] if x)
        if (j.get("job_country") or "").upper() == "IN":
            loc += ", India"
        remote = bool(j.get("job_is_remote")) or None
        if not ctx.prefilter(j.get("job_title", ""), loc, remote):
            continue
        publisher = j.get("job_publisher") or "JSearch"
        out.append(RawJob(
            source=f"JSearch ({publisher})", external_id=f"js-{j.get('job_id')}", company=j.get("employer_name", ""),
            title=j.get("job_title", ""), location=loc, url=j.get("job_apply_link") or j.get("job_google_link", ""),
            description=j.get("job_description", ""), posted_at=to_iso(j.get("job_posted_at_datetime_utc")),
            is_remote=remote,
        ))
    return out


async def jsearch(ctx: FetchContext) -> list[RawJob]:
    if not config.RAPIDAPI_KEY:
        return []
    last = db.kv_get("jsearch_last_run", 0)
    if time.time() - last < config.JSEARCH_MIN_HOURS * 3600:
        return []  # protect the free-tier monthly quota
    db.kv_set("jsearch_last_run", time.time())
    return await gather_lists(_jsearch_query(ctx, q) for q in JSEARCH_QUERIES)
