import asyncio
from dataclasses import dataclass, field
from typing import Callable

import httpx


@dataclass
class RawJob:
    source: str
    external_id: str
    company: str
    title: str
    location: str
    url: str
    description: str = ""          # plain text
    posted_at: str | None = None   # ISO-8601
    is_remote: bool | None = None
    location_extra: str = ""       # e.g. remote region restrictions


@dataclass
class FetchContext:
    client: httpx.AsyncClient
    companies: dict                       # contents of companies.json
    queries: list[str]
    # Quick title/location check so sources can skip expensive detail requests.
    prefilter: Callable[[str, str, bool | None], bool]
    errors: list[str] = field(default_factory=list)
    sem: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(8))

    async def _request(self, method: str, url: str, **kw) -> httpx.Response:
        """One retry on timeouts / connection errors / 5xx, then give up."""
        for attempt in range(2):
            try:
                async with self.sem:
                    r = await self.client.request(method, url, **kw)
                if r.status_code >= 500 and attempt == 0:
                    await asyncio.sleep(2)
                    continue
                r.raise_for_status()
                return r
            except (httpx.TimeoutException, httpx.TransportError):
                if attempt == 1:
                    raise
                await asyncio.sleep(2)
        raise RuntimeError("unreachable")

    async def get_json(self, url: str, **kw):
        return (await self._request("GET", url, **kw)).json()

    async def post_json(self, url: str, payload: dict, **kw):
        return (await self._request("POST", url, json=payload, **kw)).json()

    async def get_text(self, url: str, **kw) -> str:
        return (await self._request("GET", url, **kw)).text

    def error(self, where: str, exc: Exception):
        msg = str(exc)
        if isinstance(exc, httpx.HTTPStatusError):
            msg = f"HTTP {exc.response.status_code}"
        self.errors.append(f"{where}: {msg[:160] or type(exc).__name__}")


async def gather_lists(coros) -> list:
    out = []
    for res in await asyncio.gather(*coros):
        out.extend(res or [])
    return out
