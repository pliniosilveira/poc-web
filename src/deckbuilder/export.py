"""Decklist export (requirements FR-11).

Two formats, deliberately:

* ``plain``    -- quantity + name only. Maximum portability; the always-works
                  fallback. Site-specific syntax does not transfer between
                  deckbuilders, so the default output stays boring on purpose.
* ``enriched`` -- adds set code and collector number for exact printing/price
                  matching.

OPEN: the exact commander-designation syntax (``*CMDR*`` and variants) and
set-code handling differ between Moxfield and Archidekt and are not covered by
either site's primary documentation. ``CommanderStyle`` exists so the choice is
a parameter rather than a guess -- resolve empirically before relying on
anything other than SECTION.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .models import Card, Deck


class CommanderStyle(str, Enum):
    #: Separate "Commander" heading. Widely understood; the safe default.
    SECTION = "section"
    #: Inline ``*CMDR*`` suffix. UNVERIFIED against primary docs.
    INLINE_TAG = "inline_tag"
    #: Archidekt backtick category. Verified syntax for categories generally.
    BACKTICK = "backtick"


@dataclass(frozen=True)
class Printing:
    """Optional per-card printing detail for the enriched format."""

    set_code: str
    collector_number: str


def _line(card: Card, printing: Printing | None, *, qty: int = 1) -> str:
    if printing is None:
        return f"{qty} {card.name}"
    return f"{qty} {card.name} ({printing.set_code.upper()}) {printing.collector_number}"


def to_plain(deck: Deck, *, style: CommanderStyle = CommanderStyle.SECTION) -> str:
    """Names-only export. The format to use when in doubt."""
    return _render(deck, printings=None, style=style)


def to_enriched(
    deck: Deck,
    printings: dict[str, Printing],
    *,
    style: CommanderStyle = CommanderStyle.SECTION,
) -> str:
    """Export with set codes, for exact printing and price matching."""
    return _render(deck, printings=printings, style=style)


def _render(
    deck: Deck,
    printings: dict[str, Printing] | None,
    *,
    style: CommanderStyle,
) -> str:
    def p(card: Card) -> Printing | None:
        return printings.get(card.name) if printings else None

    lines: list[str] = []

    if style is CommanderStyle.SECTION:
        lines.append("Commander")
        lines.extend(_line(c, p(c)) for c in deck.commanders)
        lines.append("")
        lines.append("Deck")
        lines.extend(_line(c, p(c)) for c in deck.mainboard)
    elif style is CommanderStyle.INLINE_TAG:
        lines.extend(f"{_line(c, p(c))} *CMDR*" for c in deck.commanders)
        lines.extend(_line(c, p(c)) for c in deck.mainboard)
    else:  # BACKTICK
        lines.extend(f"{_line(c, p(c))} `Commander`" for c in deck.commanders)
        lines.extend(_line(c, p(c)) for c in deck.mainboard)

    return "\n".join(lines).rstrip() + "\n"


def buy_list(deck: Deck) -> tuple[list[tuple[str, float | None]], float]:
    """Cards not already owned, plus the EUR total.

    No proxies (OQ-3), so this is real money and gets its own artifact.
    """
    rows = [(c.name, c.price_eur) for c in deck.all_cards if not c.owned]
    rows.sort(key=lambda r: (-(r[1] or 0.0), r[0]))
    total = round(sum(r[1] or 0.0 for r in rows), 2)
    return rows, total


def buy_list_report(deck: Deck, *, price_date: str) -> str:
    rows, total = buy_list(deck)
    if not rows:
        return "Nothing to buy -- every card is already in your collection."
    lines = [f"Buy list ({len(rows)} cards) -- prices as of {price_date}", ""]
    for name, price in rows:
        shown = f"EUR {price:.2f}" if price is not None else "no price"
        lines.append(f"  {shown:>12}  {name}")
    lines.append("")
    lines.append(f"  {'EUR ' + format(total, '.2f'):>12}  TOTAL")
    unpriced = sum(1 for _, p in rows if p is None)
    if unpriced:
        lines.append(f"  ({unpriced} card(s) missing a price -- total is a lower bound)")
    return "\n".join(lines)
