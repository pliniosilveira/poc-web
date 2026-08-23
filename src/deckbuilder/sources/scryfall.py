"""Scryfall client with correct API etiquette.

Three things here are not optional, and each has burned real projects:

1. **User-Agent.** Scryfall requires it and explicitly warns that default
   library values ("python-requests/2.x") are flagged as junk traffic. This is
   the most common cause of unexplained blocks, so the client refuses to
   construct without one.
2. **Two-tier rate limits.** search / named / random / collection are limited to
   2 requests/second; everything else to 10/second. The widely-quoted "10/sec"
   figure is only half the story.
3. **Bulk download URLs rotate daily.** They must be resolved from
   ``/bulk-data`` at runtime and never hardcoded.

The HTTP layer is injected so all of this is testable without network access.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

API_BASE = "https://api.scryfall.com"

#: Endpoint prefixes limited to 2 req/sec rather than 10.
SEARCH_CLASS: tuple[str, ...] = (
    "/cards/search",
    "/cards/named",
    "/cards/random",
    "/cards/collection",
)

SEARCH_MIN_INTERVAL = 0.5  # 2/sec
DEFAULT_MIN_INTERVAL = 0.1  # 10/sec

#: Scryfall's own words: prices are "dangerously stale after 24 hours".
PRICE_STALE_AFTER_SECONDS = 24 * 60 * 60


class ScryfallError(RuntimeError):
    pass


class RateLimited(ScryfallError):
    """HTTP 429. Scryfall locks access for ~30s and may ban persistent abusers."""


#: transport(method, url, headers, json_body) -> (status, parsed_json)
Transport = Callable[[str, str, dict[str, str], dict[str, Any] | None], tuple[int, Any]]


@dataclass
class RateLimiter:
    """Per-class minimum spacing between requests."""

    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    _last: dict[str, float] = field(default_factory=dict)

    def wait(self, bucket: str, min_interval: float) -> float:
        now = self.clock()
        last = self._last.get(bucket)
        slept = 0.0
        if last is not None:
            elapsed = now - last
            if elapsed < min_interval:
                slept = min_interval - elapsed
                self.sleep(slept)
        self._last[bucket] = self.clock()
        return slept


def interval_for(path: str) -> float:
    return SEARCH_MIN_INTERVAL if path.startswith(SEARCH_CLASS) else DEFAULT_MIN_INTERVAL


def bucket_for(path: str) -> str:
    return "search" if path.startswith(SEARCH_CLASS) else "default"


@dataclass
class ScryfallClient:
    """Minimal, well-behaved Scryfall client.

    ``user_agent`` must name the application and version, e.g.
    ``"mtg-deckbuilder/0.1 (+https://github.com/pliniosilveira/mtg-deckbuilder)"``.
    """

    user_agent: str
    transport: Transport
    limiter: RateLimiter = field(default_factory=RateLimiter)
    base: str = API_BASE

    def __post_init__(self) -> None:
        ua = (self.user_agent or "").strip()
        if not ua:
            raise ValueError(
                "Scryfall requires a descriptive User-Agent naming your app and version."
            )
        low = ua.lower()
        for junk in ("python-requests", "urllib", "curl/", "httpx/", "aiohttp", "go-http-client"):
            if low.startswith(junk):
                raise ValueError(
                    f"User-Agent {ua!r} looks like an HTTP library default; Scryfall flags "
                    "these as junk traffic. Name your application instead."
                )

    @property
    def headers(self) -> dict[str, str]:
        # Both headers are mandatory.
        return {"User-Agent": self.user_agent, "Accept": "application/json;q=0.9,*/*;q=0.8"}

    def get(self, path: str, *, _method: str = "GET", body: dict[str, Any] | None = None) -> Any:
        self.limiter.wait(bucket_for(path), interval_for(path))
        status, payload = self.transport(_method, f"{self.base}{path}", self.headers, body)
        if status == 429:
            raise RateLimited(
                "Scryfall returned 429. Access is limited for ~30s; back off before retrying."
            )
        if status >= 400:
            detail = ""
            if isinstance(payload, dict):
                detail = f": {payload.get('details') or payload.get('message') or ''}"
            raise ScryfallError(f"Scryfall {status} for {path}{detail}")
        return payload

    # -- Bulk data -------------------------------------------------------

    def bulk_download_uri(self, kind: str = "default_cards") -> str:
        """Resolve a bulk file URL at runtime.

        The URLs rotate daily, so hardcoding one guarantees a future 404.
        """
        payload = self.get("/bulk-data")
        entries = payload.get("data", []) if isinstance(payload, dict) else []
        for entry in entries:
            if entry.get("type") == kind:
                uri = entry.get("download_uri")
                if not uri:
                    raise ScryfallError(f"Bulk entry {kind!r} has no download_uri.")
                return uri
        available = ", ".join(sorted(e.get("type", "?") for e in entries)) or "none"
        raise ScryfallError(f"No bulk data of type {kind!r}. Available: {available}")

    # -- Cards -----------------------------------------------------------

    def named(self, name: str, *, exact: bool = True) -> Any:
        key = "exact" if exact else "fuzzy"
        return self.get(f"/cards/named?{key}={_q(name)}")

    def search(self, query: str) -> Any:
        return self.get(f"/cards/search?q={_q(query)}")

    def english_commander_legal(self, extra: str = "") -> Any:
        """English, paper, Commander-legal -- the project's baseline card pool."""
        q = "lang:en game:paper legal:commander"
        return self.search(f"{q} {extra}".strip())

    def game_changers(self) -> Any:
        """The Game Changers list.

        WotC publishes no machine-readable form, so Scryfall's ``is:gamechanger``
        predicate is the correct integration path.
        """
        return self.english_commander_legal("is:gamechanger")


def _q(value: str) -> str:
    from urllib.parse import quote

    return quote(value, safe="")


def price_eur(card_json: dict[str, Any], *, foil: bool = False) -> float | None:
    """EUR price from a Scryfall card object.

    Cardmarket is not accepting new API applications, so Scryfall's
    Cardmarket-derived ``prices.eur`` is the pricing source for this project.
    """
    prices = card_json.get("prices") or {}
    raw = prices.get("eur_foil" if foil else "eur")
    if raw in (None, ""):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def is_english(card_json: dict[str, Any]) -> bool:
    return (card_json.get("lang") or "").lower() == "en"
