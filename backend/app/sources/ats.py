"""Company career sites hosted on common Applicant Tracking Systems (public job-board APIs)."""
import asyncio

from ..textutil import html_to_text, to_iso
from .base import FetchContext, RawJob, gather_lists


# ---------------- Greenhouse ----------------
async def _greenhouse_one(ctx: FetchContext, token: str, name: str) -> list[RawJob]:
    try:
        data = await ctx.get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "true"})
    except Exception as e:
        ctx.error(f"Greenhouse/{token}", e)
        return []
    out = []
    for j in data.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        offices = ", ".join(o.get("name", "") for o in j.get("offices", []) if o.get("name"))
        if not ctx.prefilter(j.get("title", ""), f"{loc} {offices}", None):
            continue
        out.append(RawJob(
            source="Greenhouse", external_id=f"gh-{token}-{j['id']}", company=name,
            title=j.get("title", ""), location=loc or offices, url=j.get("absolute_url", ""),
            description=html_to_text(j.get("content")), posted_at=to_iso(j.get("first_published") or j.get("updated_at")),
            location_extra=offices,
        ))
    return out


async def greenhouse(ctx: FetchContext) -> list[RawJob]:
    comps = ctx.companies.get("greenhouse", {})
    return await gather_lists(_greenhouse_one(ctx, t, n) for t, n in comps.items())


# ---------------- Lever ----------------
async def _lever_one(ctx: FetchContext, slug: str, name: str, host: str) -> list[RawJob]:
    try:
        data = await ctx.get_json(f"https://{host}/v0/postings/{slug}", params={"mode": "json"})
    except Exception as e:
        ctx.error(f"Lever/{slug}", e)
        return []
    out = []
    for j in data:
        cats = j.get("categories") or {}
        loc = cats.get("location") or ""
        all_locs = ", ".join(cats.get("allLocations") or [])
        remote = (j.get("workplaceType") == "remote") or None
        if not ctx.prefilter(j.get("text", ""), f"{loc} {all_locs}", remote):
            continue
        parts = [j.get("descriptionPlain") or ""]
        for lst in j.get("lists") or []:
            parts.append(f"\n{lst.get('text', '')}\n{html_to_text(lst.get('content'))}")
        parts.append(j.get("additionalPlain") or "")
        out.append(RawJob(
            source="Lever", external_id=f"lv-{slug}-{j['id']}", company=name, title=j.get("text", ""),
            location=loc or all_locs, url=j.get("hostedUrl", ""), description="\n".join(parts).strip(),
            posted_at=to_iso(j.get("createdAt")), is_remote=remote, location_extra=all_locs,
        ))
    return out


async def lever(ctx: FetchContext) -> list[RawJob]:
    comps = ctx.companies.get("lever", {})
    eu = ctx.companies.get("lever_eu", {})
    return await gather_lists(
        [_lever_one(ctx, s, n, "api.lever.co") for s, n in comps.items()]
        + [_lever_one(ctx, s, n, "api.eu.lever.co") for s, n in eu.items()]
    )


# ---------------- Ashby ----------------
async def _ashby_one(ctx: FetchContext, board: str, name: str) -> list[RawJob]:
    try:
        data = await ctx.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    except Exception as e:
        ctx.error(f"Ashby/{board}", e)
        return []
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        loc = j.get("location") or ""
        secondary = ", ".join(
            s.get("location", "") for s in j.get("secondaryLocations") or [] if isinstance(s, dict)
        )
        remote = bool(j.get("isRemote")) or None
        if not ctx.prefilter(j.get("title", ""), f"{loc} {secondary}", remote):
            continue
        out.append(RawJob(
            source="Ashby", external_id=f"ab-{board}-{j.get('id') or j.get('jobUrl')}", company=name,
            title=j.get("title", ""), location=loc, url=j.get("jobUrl") or j.get("applyUrl", ""),
            description=j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml")),
            posted_at=to_iso(j.get("publishedAt")), is_remote=remote, location_extra=secondary,
        ))
    return out


async def ashby(ctx: FetchContext) -> list[RawJob]:
    comps = ctx.companies.get("ashby", {})
    return await gather_lists(_ashby_one(ctx, b, n) for b, n in comps.items())


# ---------------- SmartRecruiters ----------------
async def _sr_detail(ctx: FetchContext, company: str, name: str, p: dict, loc: str, remote) -> RawJob | None:
    url = f"https://jobs.smartrecruiters.com/{company}/{p['id']}"
    desc = ""
    try:
        d = await ctx.get_json(f"https://api.smartrecruiters.com/v1/companies/{company}/postings/{p['id']}")
        url = d.get("postingUrl") or d.get("applyUrl") or url
        sections = (d.get("jobAd") or {}).get("sections") or {}
        desc = "\n\n".join(
            f"{s.get('title', '')}\n{html_to_text(s.get('text'))}"
            for s in sections.values() if isinstance(s, dict) and s.get("text")
        )
    except Exception as e:
        ctx.error(f"SmartRecruiters/{company}/{p['id']}", e)
    return RawJob(
        source="SmartRecruiters", external_id=f"sr-{company}-{p['id']}", company=name, title=p.get("name", ""),
        location=loc, url=url, description=desc, posted_at=to_iso(p.get("releasedDate")), is_remote=remote,
    )


async def _sr_one(ctx: FetchContext, company: str, name: str) -> list[RawJob]:
    postings, offset = [], 0
    try:
        while offset < 1000:
            data = await ctx.get_json(
                f"https://api.smartrecruiters.com/v1/companies/{company}/postings",
                params={"limit": 100, "offset": offset, "country": "in"},
            )
            batch = data.get("content", [])
            postings.extend(batch)
            if len(batch) < 100:
                break
            offset += 100
    except Exception as e:
        ctx.error(f"SmartRecruiters/{company}", e)
    tasks = []
    for p in postings:
        l = p.get("location") or {}
        loc = l.get("fullLocation") or ", ".join(x for x in [l.get("city"), l.get("region"), l.get("country")] if x)
        if l.get("country", "").lower() == "in" and "india" not in loc.lower():
            loc += ", India"
        remote = bool(l.get("remote")) or None
        if ctx.prefilter(p.get("name", ""), loc, remote):
            tasks.append(_sr_detail(ctx, company, name, p, loc, remote))
    return await gather_lists([_wrap(t) for t in tasks])


async def _wrap(coro):
    r = await coro
    return [r] if r else []


async def smartrecruiters(ctx: FetchContext) -> list[RawJob]:
    comps = ctx.companies.get("smartrecruiters", {})
    return await gather_lists(_sr_one(ctx, c, n) for c, n in comps.items())


# ---------------- Workday ----------------
WORKDAY_TERMS = ["intern", "graduate", "software engineer", "data", "machine learning"]
WORKDAY_DELAY = 2.0  # seconds between requests; Workday rate-limits aggressively


async def _wd_one(ctx: FetchContext, cfg: dict) -> list[RawJob]:
    host, tenant, site, name = cfg["host"], cfg["tenant"], cfg["site"], cfg["name"]
    base = f"https://{host}/wday/cxs/{tenant}/{site}"
    found: dict[str, dict] = {}
    for term in cfg.get("search_terms") or WORKDAY_TERMS:
        try:
            for offset in (0, 20):
                await asyncio.sleep(WORKDAY_DELAY)
                data = await ctx.post_json(
                    f"{base}/jobs",
                    {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": f"{term} India"},
                )
                posts = data.get("jobPostings", [])
                for p in posts:
                    if p.get("externalPath"):
                        found.setdefault(p["externalPath"], p)
                if len(posts) < 20:
                    break
        except Exception as e:
            ctx.error(f"Workday/{tenant}", e)
            if "429" in str(e) or "HTTP 4" in (ctx.errors[-1] if ctx.errors else ""):
                break  # blocked or misconfigured: skip the rest of this tenant's searches
            continue

    async def detail(path: str, p: dict) -> list[RawJob]:
        loc = p.get("locationsText", "")
        await asyncio.sleep(WORKDAY_DELAY)
        try:
            d = (await ctx.get_json(f"{base}{path}")).get("jobPostingInfo", {})
        except Exception as e:
            ctx.error(f"Workday/{tenant}{path}", e)
            return []
        full_loc = d.get("location") or loc
        extra = ", ".join(d.get("additionalLocations") or [])
        if not ctx.prefilter(d.get("title", p.get("title", "")), f"{full_loc} {extra}", None):
            return []
        return [RawJob(
            source="Workday", external_id=f"wd-{tenant}-{d.get('jobReqId') or path}", company=name,
            title=d.get("title") or p.get("title", ""), location=full_loc,
            url=d.get("externalUrl") or f"https://{host}/en-US/{site}{path}",
            description=html_to_text(d.get("jobDescription")), posted_at=to_iso(d.get("startDate")),
            location_extra=extra,
        )]

    # Only fetch details for postings whose title/location summary passes the quick filter.
    cand = [
        (path, p) for path, p in found.items()
        if ctx.prefilter(p.get("title", ""), p.get("locationsText", ""), None)
        or "locations" in (p.get("locationsText", "").lower())
    ]
    out = []
    for path, p in cand[:60]:  # sequential + capped to stay under rate limits
        out.extend(await detail(path, p))
    return out


async def workday(ctx: FetchContext) -> list[RawJob]:
    # Tenants are fetched one after another (not in parallel) to avoid HTTP 429s.
    out = []
    for cfg in ctx.companies.get("workday", []):
        out.extend(await _wd_one(ctx, cfg))
    return out
