"""Commander legality validation (requirements FR-6).

This is the safety net for everything else, which is why it is built before the
interesting parts. Two jobs:

1. Reject illegal decks. A deck that fails here must never be shown to the user.
2. Catch model hallucinations. Every card name reaching output must resolve
   against the card database -- see ``validate_names``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import Enum

from .models import Card, Color, Deck

DECK_SIZE = 100


class Severity(str, Enum):
    ERROR = "error"  # blocks output
    WARNING = "warning"  # surfaced, does not block


@dataclass(frozen=True)
class Violation:
    code: str
    message: str
    severity: Severity = Severity.ERROR
    cards: tuple[str, ...] = ()


@dataclass
class ValidationResult:
    violations: list[Violation]

    @property
    def errors(self) -> list[Violation]:
        return [v for v in self.violations if v.severity is Severity.ERROR]

    @property
    def warnings(self) -> list[Violation]:
        return [v for v in self.violations if v.severity is Severity.WARNING]

    @property
    def ok(self) -> bool:
        """True when the deck may be shown to the user."""
        return not self.errors

    def __bool__(self) -> bool:
        return self.ok

    def report(self) -> str:
        if self.ok and not self.warnings:
            return "LEGAL: all checks passed."
        lines = ["LEGAL" if self.ok else "ILLEGAL"]
        for v in self.violations:
            lines.append(f"  [{v.severity.value}] {v.code}: {v.message}")
        return "\n".join(lines)


def validate_names(names: list[str], known: set[str]) -> ValidationResult:
    """Guard against invented cards.

    An LLM-driven builder will confidently produce plausible-sounding card names
    that do not exist. Nothing reaches output without passing through here.
    """
    unknown = sorted({n for n in names if n not in known})
    if not unknown:
        return ValidationResult([])
    return ValidationResult(
        [
            Violation(
                "unknown_card",
                f"{len(unknown)} card name(s) do not exist in the card database: "
                + ", ".join(unknown[:10])
                + ("..." if len(unknown) > 10 else ""),
                cards=tuple(unknown),
            )
        ]
    )


def _check_size(deck: Deck) -> list[Violation]:
    n_cmd = len(deck.commanders)
    if n_cmd == 0:
        return [Violation("no_commander", "Deck has no commander.")]
    if n_cmd > 2:
        return [
            Violation(
                "too_many_commanders",
                f"Deck has {n_cmd} commanders; at most 2 are legal (partners/background).",
            )
        ]
    if deck.size != DECK_SIZE:
        return [
            Violation(
                "deck_size",
                f"Deck has {deck.size} cards including commander(s); must be exactly {DECK_SIZE}.",
            )
        ]
    return []


def _check_commanders(deck: Deck) -> list[Violation]:
    out: list[Violation] = []
    for c in deck.commanders:
        if not c.can_be_commander():
            out.append(
                Violation(
                    "illegal_commander",
                    f"{c.name!r} is not a legal commander "
                    "(not a legendary creature and lacks explicit permission).",
                    cards=(c.name,),
                )
            )
    if len(deck.commanders) == 2:
        texts = [c.oracle_text.lower() for c in deck.commanders]
        pairable = any(
            kw in t
            for t in texts
            for kw in ("partner", "friends forever", "choose a background", "doctor's companion")
        )
        if not pairable:
            out.append(
                Violation(
                    "illegal_pairing",
                    "Two commanders declared but neither has Partner, Friends forever, "
                    "Choose a Background, or Doctor's companion.",
                    cards=tuple(c.name for c in deck.commanders),
                )
            )
    return out


def _check_singleton(deck: Deck) -> list[Violation]:
    counts = Counter(c.name for c in deck.all_cards)
    exempt = {c.name for c in deck.all_cards if c.is_basic_land or c.ignores_singleton}
    dupes = sorted(n for n, k in counts.items() if k > 1 and n not in exempt)
    if not dupes:
        return []
    return [
        Violation(
            "singleton",
            "Duplicate non-basic cards: " + ", ".join(f"{n} x{counts[n]}" for n in dupes),
            cards=tuple(dupes),
        )
    ]


def _check_color_identity(deck: Deck) -> list[Violation]:
    """The check most often got wrong: identity, never mana cost."""
    allowed = deck.color_identity
    offenders: list[tuple[str, frozenset[Color]]] = []
    for c in deck.mainboard:
        extra = c.color_identity - allowed
        if extra:
            offenders.append((c.name, extra))
    if not offenders:
        return []
    allowed_s = "".join(sorted(c.value for c in allowed)) or "colourless"
    return [
        Violation(
            "color_identity",
            f"{len(offenders)} card(s) outside the commander's colour identity ({allowed_s}): "
            + ", ".join(
                f"{n} ({''.join(sorted(x.value for x in extra))})" for n, extra in offenders[:10]
            )
            + ("..." if len(offenders) > 10 else ""),
            cards=tuple(n for n, _ in offenders),
        )
    ]


def _check_banned(deck: Deck) -> list[Violation]:
    banned = sorted({c.name for c in deck.all_cards if c.banned_in_commander})
    if not banned:
        return []
    return [
        Violation("banned", "Banned in Commander: " + ", ".join(banned), cards=tuple(banned))
    ]


def _check_english(deck: Deck) -> list[Violation]:
    missing = sorted({c.name for c in deck.all_cards if not c.has_english_printing})
    if not missing:
        return []
    return [
        Violation(
            "no_english_printing",
            "No English printing available: " + ", ".join(missing),
            cards=tuple(missing),
        )
    ]


def validate(deck: Deck) -> ValidationResult:
    """Run every hard legality check. Failures block output."""
    violations: list[Violation] = []
    for check in (
        _check_size,
        _check_commanders,
        _check_singleton,
        _check_color_identity,
        _check_banned,
        _check_english,
    ):
        violations.extend(check(deck))
    return ValidationResult(violations)


def check_budget(
    deck: Deck,
    *,
    total_eur: float | None = None,
    max_card_eur: float | None = None,
    owned_are_free: bool = True,
) -> ValidationResult:
    """Budget is a hard constraint: no proxies means this is real money (OQ-3)."""
    violations: list[Violation] = []
    if max_card_eur is not None:
        over = sorted(
            {
                c.name
                for c in deck.all_cards
                if not (owned_are_free and c.owned)
                and c.price_eur is not None
                and c.price_eur > max_card_eur
            }
        )
        if over:
            violations.append(
                Violation(
                    "per_card_ceiling",
                    f"{len(over)} card(s) above the EUR {max_card_eur:.2f} per-card ceiling: "
                    + ", ".join(over[:10]),
                    cards=tuple(over),
                )
            )
    if total_eur is not None:
        spend = deck.total_price_eur(owned_are_free=owned_are_free)
        if spend > total_eur:
            violations.append(
                Violation(
                    "budget_total",
                    f"Buy-list total EUR {spend:.2f} exceeds budget EUR {total_eur:.2f} "
                    f"(over by EUR {spend - total_eur:.2f}).",
                )
            )
    unpriced = sorted({c.name for c in deck.all_cards if c.price_eur is None and not c.owned})
    if unpriced and (total_eur is not None or max_card_eur is not None):
        violations.append(
            Violation(
                "missing_price",
                f"{len(unpriced)} card(s) have no EUR price; budget check is incomplete.",
                severity=Severity.WARNING,
                cards=tuple(unpriced),
            )
        )
    return ValidationResult(violations)
