# mtg-deckbuilder

A Commander (EDH) deckbuilding assistant. You describe what you want in plain
language — colours, themes, your playgroup, a budget in EUR — and it does the
research and hands back an importable decklist.

> **Status: early.** The data, validation, geometry and export layers exist and
> are tested. The conversational layer and the card-selection engine do not yet.
> See [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) for the full design.

## Why

Deckbuilding requires holding a lot of context at once — the metagame, what your
pod does, what exists, what it costs, and whether the 100 cards actually
function together. Finding good cards is the easy part; EDHREC already does
that. The hard part is **reconciling conflicting soft constraints** — "I hate
blue", "my pod plays lots of removal", "keep it under €150" — against hard
structural requirements. That reconciliation is what this tool is for.

## Design decisions

| Decision | Choice |
|---|---|
| Format | Commander / EDH only |
| Currency & language | EUR, English printings only |
| Power calibration | Official Commander Brackets 1–5 |
| Constraint strength | Declared per constraint by the user — nothing is globally hard or soft |
| Optimisation default | Strongest build; deviation on request |
| Proxies | No — budget is a real constraint |
| Pod scope | One playgroup |

## Architecture

```
src/deckbuilder/
  roles.py       12-role card taxonomy (fixed interface)
  models.py      Card, Deck, Constraint, DeckBrief, PodProfile
  validation.py  Commander legality + hallucination guard
  geometry.py    Templates, mana curve, colour-source math
  export.py      Moxfield/Archidekt decklist + buy list
  sources/
    scryfall.py  API client with correct etiquette
```

The validation layer is built first on purpose. It is the safety net: an
LLM-driven builder will confidently invent plausible-sounding card names, so
nothing reaches output without resolving against the card database.

## Data sources

| Need | Source | Licence |
|---|---|---|
| Card data, EUR prices, legality, `is:gamechanger` | [Scryfall](https://scryfall.com/docs/api) | Usage guidelines |
| Bulk data, `edhrecRank`, `edhrecSaltiness` | [MTGJSON](https://mtgjson.com) | MIT |
| Combos, bracket estimation, decklist parsing | [Commander Spellbook](https://commanderspellbook.com) | MIT |

**On pricing:** Cardmarket is not accepting new API applications, so EUR pricing
comes from Scryfall's Cardmarket-derived `prices.eur` field. Cardmarket remains
the place to buy, just not the place to query.

**On EDHREC:** it has no API and its terms forbid automated queries. The
legitimate route to its signal is MTGJSON's `edhrecRank` / `edhrecSaltiness`
fields. This project does not scrape EDHREC.

### API etiquette (enforced in code, not left to discipline)

- A descriptive `User-Agent` is **required** — the client refuses to construct
  without one, and rejects HTTP-library defaults, which Scryfall flags as junk
  traffic. This is the most common cause of unexplained blocks.
- Rate limits are **two-tier**: 2 req/sec for `search`/`named`/`random`/
  `collection`, 10 req/sec elsewhere.
- Bulk download URLs **rotate daily** and are resolved from `/bulk-data` at
  runtime, never hardcoded.

## Development

```bash
pip install -e ".[dev]"
pytest
```

61 tests, no network required — the HTTP layer is injected, so the whole suite
runs offline.

### Known gaps

- **Mana-base numbers are provisional.** `geometry.SOURCES_TABLE_VERIFIED` is
  `False` and every report carries a caveat. The real figures come from Frank
  Karsten's hypergeometric analysis and have not yet been sourced. A wrong mana
  base punishes you silently in every game, so these are deliberately flagged
  rather than quietly shipped.
- **Commander-designation export syntax is unverified.** `*CMDR*` and set-code
  handling differ between Moxfield and Archidekt and are not covered by either
  site's documentation. `CommanderStyle` makes it a parameter rather than a
  guess; the `SECTION` default is the safe one.

## Legal

This project displays no card images and generates no printable card artifacts.
It is a text-based deckbuilding tool.

mtg-deckbuilder is unofficial Fan Content permitted under the Fan Content
Policy. Not approved/endorsed by Wizards. Portions of the materials used are
property of Wizards of the Coast. ©Wizards of the Coast LLC.

## Licence

MIT
# poc-web
Proof-of-concept static site served via GitHub Pages
