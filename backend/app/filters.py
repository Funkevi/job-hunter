"""Relevance filters: role category, experience level and location (India / remote)."""
import re

# ---------------- Role categories (matched against the job title) ----------------
ROLE_PATTERNS: dict[str, list[str]] = {
    "AI / ML": [
        r"\bai\b", r"artificial intelligence", r"machine learning", r"\bml\b", r"\bmle\b", r"\bllm",
        r"gen ?ai", r"generative", r"deep learning", r"\bnlp\b", r"computer vision", r"applied scientist",
        r"research engineer", r"research scientist", r"prompt engineer", r"\bagents?\b", r"\bmlops\b",
    ],
    "Data": [
        r"\bdata\b", r"analytics", r"(?:business|product|bi|reporting|mis|marketing|quantitative)\s+analyst",
        r"business intelligence", r"\bbi\b", r"\betl\b",
    ],
    "DevOps / Cloud": [
        r"devops", r"dev ops", r"\bsre\b", r"site reliability", r"cloud", r"platform engineer",
        r"infrastructure", r"devsecops", r"release engineer", r"build engineer", r"systems engineer",
        r"kubernetes", r"\baws\b", r"azure",
    ],
    "QA / Testing": [
        r"\bqa\b", r"quality", r"\btest", r"\bsdet\b", r"automation engineer",
    ],
    "Software": [
        r"software", r"developer", r"\bdev\b", r"programmer", r"\bsde\b", r"\bswe\b", r"\bmts\b",
        r"member of technical staff", r"back[\s-]?end", r"front[\s-]?end", r"full[\s-]?stack", r"\bweb\b",
        r"mobile", r"android", r"\bios\b", r"python", r"\bjava\b", r"react", r"node", r"golang", r"\.net",
        r"coding", r"product engineer", r"forward deployed", r"application engineer.*(?:software|cloud)",
        r"api engineer", r"integration engineer", r"engineering intern", r"\bui\b", r"\bux engineer",
    ],
}
_ROLE_RE = {cat: re.compile("|".join(p), re.I) for cat, p in ROLE_PATTERNS.items()}

# Titles that contain "engineer" etc. but aren't tech roles.
NON_TECH_TITLE = re.compile(
    r"sales|account (?:executive|manager)|recruit|talent|market(?:ing|er)|growth|community|\bhr\b|human resources|finance|"
    r"accountant|legal|counsel|customer success|customer support|support specialist|"
    r"business development|\bbdr\b|\bsdr\b|civil engineer|mechanical engineer|electrical engineer|"
    r"chemical engineer|field engineer|sales engineer|solutions? consultant|pre-?sales|"
    r"content writer|copywriter|designer|nurse|driver|technician|warehouse|operations associate|"
    r"hardware|\bhw\b|analog|power electronics|\bweld|mechatronics|\bcad\b|manufacturing|"
    r"support agent|support analyst|support engineer|it support|help ?desk|service desk|"
    r"data entry|data center technician|tutor|teacher|annotator|transcri|product manag|program manag|"
    r"project manag|project coordinator|evaluat|annotat|\brater\b|\bai trainer|linguist|dialect|freelance|scrum master|business analyst",
    re.I,
)


def clean_title(title: str) -> str:
    return re.sub(r"[_|]+", " ", title or "")


def classify_role(title: str) -> list[str]:
    """Return matching role categories; empty list means not a target tech role."""
    title = clean_title(title)
    if not title or NON_TECH_TITLE.search(title):
        return []
    cats = [cat for cat, rx in _ROLE_RE.items() if rx.search(title)]
    # "Software" is a catch-all; drop it when a more specific category matched.
    if len(cats) > 1 and "Software" in cats:
        cats.remove("Software")
    return cats


# ---------------- Experience level ----------------
SENIOR_TITLE = re.compile(
    r"\bsenior\b|\bsr\.?\b|\blead\b|\bprincipal\b|\bstaff\b|\bmanager\b|\bdirector\b|\bhead\b|"
    r"\bvp\b|vice president|\barchitect\b|\bchief\b|\bcto\b|\bexpert\b|\bspecialist ii\b|"
    r"\b(?:ii|iii|iv|v)\b|\b(?:engineer|developer|sde|swe|scientist|analyst)\s*[2-5]\b|\b(?:l|level\s*)[4-9]\b|\bsde\s*(?:2|3|ii|iii)\b|\bengineer\s*(?:3|4|iii|iv)\b|"
    r"\bexperienced\b|\bmid[\s-]?level\b|\bmid[\s-]?senior\b|\bfounding\b|\bdeputy\b",
    re.I,
)
INTERN_TITLE = re.compile(r"\bintern(?:ship)?s?\b|\btrainee\b|\bapprentice", re.I)
FRESHER_TITLE = re.compile(
    r"fresher|graduate|new grad|entry[\s-]?level|\bjunior\b|\bjr\.?\b|associate|campus|"
    r"early career|university|\bsde\s*(?:1|i)\b|\bengineer\s*(?:1|i)\b|\bl[1-3]\b|0-[12] years",
    re.I,
)
# "3+ years", "minimum 4 years", "5 - 7 years of experience", "at least 3 yrs"
YEARS_RE = re.compile(
    r"(?:minimum|min\.?|at least|over|more than)?\s*(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*"
    r"(?:years?|yrs?)(?:\s+of)?(?:\s+\w+){0,4}?\s+(?:experience|exp\b)",
    re.I,
)


TITLE_YEARS_RE = re.compile(r"(\d{1,2})\s*(?:\+|-|–|to)?\s*\d{0,2}\s*\+?\s*(?:years?|yrs?)", re.I)


def min_years_required(description: str) -> int | None:
    """Smallest 'N years experience' figure mentioned in the description (None if not stated)."""
    if not description:
        return None
    nums = []
    for m in YEARS_RE.finditer(description):
        n = int(m.group(1))
        if 0 <= n <= 20:
            nums.append(n)
    return min(nums) if nums else None


def classify_level(title: str, description: str, max_years: int) -> str | None:
    """Return 'Intern', 'Fresher', 'Junior' or 'Unspecified', or None when the job is too senior."""
    title = clean_title(title)
    m = TITLE_YEARS_RE.search(title)
    if m and int(m.group(1)) > max_years:
        return None
    if INTERN_TITLE.search(title):
        return "Intern"
    if SENIOR_TITLE.search(title):
        return None
    years = min_years_required(description)
    if FRESHER_TITLE.search(title):
        return "Fresher" if years is None or years <= max_years else None
    if years is None:
        return "Unspecified"
    if years == 0:
        return "Fresher"
    if years <= max_years:
        return "Junior"
    return None


# ---------------- Location ----------------
INDIA_RE = re.compile(
    r"\bindia\b|bengaluru|bangalore|hyderabad|\bpune\b|chennai|mumbai|navi mumbai|delhi|\bncr\b|"
    r"gurgaon|gurugram|noida|kolkata|ahmedabad|kochi|cochin|jaipur|chandigarh|indore|coimbatore|"
    r"trivandrum|thiruvananthapuram|mysore|mysuru|vadodara|nagpur|bhubaneswar|visakhapatnam|"
    r"vizag|lucknow|mangalore|mangaluru|surat|\bgoa\b|\bIND\b",
    re.I,
)
REMOTE_RE = re.compile(r"remote|anywhere|work from home|\bwfh\b|distributed|fully[\s-]?remote", re.I)
# Remote scopes that include someone based in India.
GLOBAL_RE = re.compile(r"worldwide|world|global|\bapac\b|\basia\b|india|\bemea\b|international|any ?where", re.I)
_FILLER_RE = re.compile(r"\b(?:only|in|the|based|first|friendly|position|job|ok|of|and|or)\b|[^a-z]+", re.I)


def _residual(text: str) -> str:
    """What's left of a location string after removing 'remote' words and filler."""
    return _FILLER_RE.sub(" ", REMOTE_RE.sub(" ", text or "")).strip()


def classify_region(location: str, is_remote: bool | None = None, extra: str = "") -> str | None:
    """Return 'India', 'Remote' or None (not open to a candidate in India).

    Remote jobs only count when they're explicitly open worldwide/Asia/APAC/India, or say just
    "Remote" with no country attached — "Remote - US" or "Remote (Germany)" are dropped.
    """
    loc = location or ""
    if INDIA_RE.search(loc):
        return "India"
    if not (is_remote or REMOTE_RE.search(loc) or GLOBAL_RE.search(loc)):
        return None
    for scope in (loc, extra):
        rest = _residual(scope)
        if not rest:
            continue  # nothing beyond "Remote" — check the next field
        return "Remote" if GLOBAL_RE.search(scope) else None
    # Flagged remote with no location detail at all.
    return "Remote"
