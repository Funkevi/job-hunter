import html
import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup


def html_to_text(raw: str | None) -> str:
    """Convert (possibly escaped) HTML into readable plain text with line breaks."""
    if not raw:
        return ""
    raw = html.unescape(raw) if "&lt;" in raw else raw
    soup = BeautifulSoup(raw, "html.parser")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for li in soup.find_all("li"):
        li.insert_before("\n• ")
    for block in soup.find_all(["p", "div", "h1", "h2", "h3", "h4", "h5", "ul", "ol", "tr"]):
        block.insert_after("\n")
    text = soup.get_text()
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def to_iso(value) -> str | None:
    """Best-effort conversion of the many date formats job APIs return into ISO-8601 UTC."""
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)):
            ts = value / 1000 if value > 1e11 else value  # ms vs s
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        s = str(value).strip()
        if s.isdigit():
            return to_iso(int(s))
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            from email.utils import parsedate_to_datetime

            dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return None


def fix_mojibake(s: str) -> str:
    """Repair UTF-8 text that was mis-decoded as Windows-1252 (e.g. 'â€“' -> '–')."""
    if s and ("â€" in s or "Ã" in s):
        try:
            return s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s.replace("â€“", "–").replace("â€”", "—").replace("â€™", "’")
    return s


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
