from __future__ import annotations

import pytest

from deckbuilder.sources.scryfall import (
    DEFAULT_MIN_INTERVAL,
    SEARCH_MIN_INTERVAL,
    RateLimited,
    RateLimiter,
    ScryfallClient,
    ScryfallError,
    interval_for,
    is_english,
    price_eur,
)

UA = "mtg-deckbuilder/0.1 (+https://github.com/pliniosilveira/mtg-deckbuilder)"


def fake_transport(status=200, payload=None, log=None):
    def _t(method, url, headers, body):
        if log is not None:
            log.append((method, url, headers, body))
        return status, payload if payload is not None else {}

    return _t


class TestUserAgent:
    def test_missing_user_agent_refused(self):
        with pytest.raises(ValueError, match="User-Agent"):
            ScryfallClient(user_agent="", transport=fake_transport())

    @pytest.mark.parametrize(
        "ua", ["python-requests/2.31.0", "curl/8.4.0", "httpx/0.27", "aiohttp/3.9"]
    )
    def test_library_default_refused(self, ua):
        """The single most common cause of unexplained Scryfall blocks."""
        with pytest.raises(ValueError, match="junk traffic"):
            ScryfallClient(user_agent=ua, transport=fake_transport())

    def test_descriptive_agent_accepted(self):
        client = ScryfallClient(user_agent=UA, transport=fake_transport())
        assert client.headers["User-Agent"] == UA

    def test_accept_header_always_sent(self):
        log: list = []
        client = ScryfallClient(user_agent=UA, transport=fake_transport(log=log))
        client.get("/cards/xyz")
        assert "Accept" in log[0][2]


class TestRateLimits:
    def test_search_class_is_two_per_second(self):
        for path in ("/cards/search?q=x", "/cards/named?exact=y", "/cards/random", "/cards/collection"):
            assert interval_for(path) == SEARCH_MIN_INTERVAL

    def test_other_endpoints_are_ten_per_second(self):
        assert interval_for("/bulk-data") == DEFAULT_MIN_INTERVAL
        assert interval_for("/sets") == DEFAULT_MIN_INTERVAL

    def test_limiter_spaces_repeat_calls(self):
        slept: list[float] = []
        t = {"now": 0.0}
        limiter = RateLimiter(sleep=slept.append, clock=lambda: t["now"])
        limiter.wait("search", 0.5)
        limiter.wait("search", 0.5)  # no time passed -> must sleep
        assert slept and slept[-1] == pytest.approx(0.5)

    def test_buckets_are_independent(self):
        slept: list[float] = []
        limiter = RateLimiter(sleep=slept.append, clock=lambda: 0.0)
        limiter.wait("search", 0.5)
        limiter.wait("default", 0.1)  # different bucket -> no wait
        assert slept == []


class TestErrors:
    def test_429_raises_rate_limited(self):
        client = ScryfallClient(user_agent=UA, transport=fake_transport(status=429))
        with pytest.raises(RateLimited):
            client.get("/cards/search?q=x")

    def test_404_raises_scryfall_error(self):
        client = ScryfallClient(
            user_agent=UA, transport=fake_transport(status=404, payload={"details": "no card"})
        )
        with pytest.raises(ScryfallError, match="no card"):
            client.get("/cards/named?exact=nope")


class TestBulkData:
    PAYLOAD = {
        "data": [
            {"type": "oracle_cards", "download_uri": "https://data.scryfall.io/oracle/a.json"},
            {"type": "default_cards", "download_uri": "https://data.scryfall.io/default/b.json"},
        ]
    }

    def test_resolves_uri_at_runtime(self):
        client = ScryfallClient(user_agent=UA, transport=fake_transport(payload=self.PAYLOAD))
        assert client.bulk_download_uri("default_cards").endswith("/default/b.json")

    def test_hits_the_bulk_endpoint_rather_than_a_hardcoded_url(self):
        log: list = []
        client = ScryfallClient(
            user_agent=UA, transport=fake_transport(payload=self.PAYLOAD, log=log)
        )
        client.bulk_download_uri()
        assert log[0][1].endswith("/bulk-data")

    def test_unknown_kind_lists_alternatives(self):
        client = ScryfallClient(user_agent=UA, transport=fake_transport(payload=self.PAYLOAD))
        with pytest.raises(ScryfallError, match="default_cards"):
            client.bulk_download_uri("nonexistent")


class TestQueries:
    def test_baseline_pool_is_english_paper_commander(self):
        log: list = []
        client = ScryfallClient(
            user_agent=UA, transport=fake_transport(payload={"data": []}, log=log)
        )
        client.english_commander_legal()
        url = log[0][1]
        assert "lang%3Aen" in url
        assert "legal%3Acommander" in url

    def test_game_changers_uses_scryfall_predicate(self):
        log: list = []
        client = ScryfallClient(
            user_agent=UA, transport=fake_transport(payload={"data": []}, log=log)
        )
        client.game_changers()
        assert "is%3Agamechanger" in log[0][1]


class TestPricing:
    def test_eur_price_parsed(self):
        assert price_eur({"prices": {"eur": "12.34"}}) == 12.34

    def test_foil_variant(self):
        assert price_eur({"prices": {"eur": "1.00", "eur_foil": "9.99"}}, foil=True) == 9.99

    def test_missing_price_is_none(self):
        assert price_eur({"prices": {"eur": None}}) is None
        assert price_eur({}) is None

    def test_language_detection(self):
        assert is_english({"lang": "en"})
        assert not is_english({"lang": "ja"})
