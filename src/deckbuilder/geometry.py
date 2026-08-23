"""Deck geometry: templates, curve, and mana base math (requirements FR-4).

IMPORTANT -- see ``SOURCES_TABLE_VERIFIED`` below. The colour-source
requirements in this module are PROVISIONAL placeholders. The real numbers come
from Frank Karsten's hypergeometric analysis and have not yet been sourced.
Every report emitted while the flag is False carries a caveat, because a wrong
mana base punishes you silently in every game.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .models import Color, Deck
from .roles import LAND_ROLES, Role

#: Flip to True only once the numbers in ``_PROVISIONAL_SOURCES`` have been
#: replaced with figures from a cited primary source.
SOURCES_TABLE_VERIFIED = False

CAVEAT = (
    "PROVISIONAL: colour-source requirements are placeholders, not sourced from "
    "Karsten's tables. Do not trust these numbers yet."
)

#: pips -> approximate sources wanted in a 100-card deck. PLACEHOLDER ONLY.
_PROVISIONAL_SOURCES: dict[int, int] = {1: 15, 2: 20, 3: 23}


@dataclass(frozen=True)
class Template:
    """Target counts per role. Defaults, not laws -- adjusted per strategy."""

    lands: tuple[int, int] = (36, 38)
    ramp: tuple[int, int] = (10, 12)
    card_advantage: tuple[int, int] = (8, 12)
    targeted_removal: tuple[int, int] = (5, 8)
    mass_removal: tuple[int, int] = (2, 4)
    protection: tuple[int, int] = (3, 5)
    notes: tuple[str, ...] = ()

    def targets(self) -> dict[Role, tuple[int, int]]:
        return {
            Role.LAND: self.lands,
            Role.RAMP: self.ramp,
            Role.CARD_ADVANTAGE: self.card_advantage,
            Role.TARGETED_REMOVAL: self.targeted_removal,
            Role.MASS_REMOVAL: self.mass_removal,
            Role.PROTECTION: self.protection,
        }


def template_for(
    *, bracket: int = 3, strategy: str = "midrange", removal_density: str = "medium"
) -> Template:
    """Baseline template, adjusted for bracket / strategy / pod.

    Adjustments are deliberately explicit and reported back, so the user can see
    what moved and why (FR-4b).
    """
    notes: list[str] = []
    t = Template()

    if strategy == "aggro":
        t = Template(lands=(33, 35), ramp=(8, 10), card_advantage=(7, 10))
        notes.append("aggro: fewer lands and less ramp for a lower curve")
    elif strategy == "control":
        t = Template(lands=(37, 39), ramp=(10, 12), card_advantage=(11, 14), protection=(6, 9))
        notes.append("control: more lands, more draw, more interaction")
    elif strategy == "combo":
        t = Template(lands=(33, 36), ramp=(12, 14), card_advantage=(9, 12), protection=(6, 9))
        notes.append("combo: heavier ramp and protection for the payoff turn")

    ca = t.card_advantage
    prot = t.protection
    if removal_density == "high":
        ca = (ca[0] + 1, ca[1] + 2)
        prot = (prot[0] + 2, prot[1] + 3)
        notes.append("pod plays heavy removal: more protection and card advantage for resilience")

    if bracket >= 4:
        notes.append("bracket 4+: faster mana and tutors permitted; expect a lower curve")
    elif bracket <= 2:
        notes.append("bracket 1-2: no Game Changers, minimal tutors, slower clock")

    return Template(
        lands=t.lands,
        ramp=t.ramp,
        card_advantage=ca,
        targeted_removal=t.targeted_removal,
        mass_removal=t.mass_removal,
        protection=prot,
        notes=tuple(notes),
    )


def role_counts(deck: Deck) -> Counter[Role]:
    """Count cards per role.

    A card with several roles contributes to each, but land-slot cards are
    counted once against LAND so utility lands are not double-charged.
    """
    counts: Counter[Role] = Counter()
    for card in deck.all_cards:
        if card.occupies_land_slot:
            counts[Role.LAND] += 1
            for r in card.roles & LAND_ROLES:
                if r is not Role.LAND:
                    counts[r] += 1
            continue
        for r in card.roles:
            counts[r] += 1
    return counts


def mana_curve(deck: Deck) -> dict[int, int]:
    """Histogram of mana values for nonland cards; 7 is a 7+ bucket."""
    curve: Counter[int] = Counter()
    for c in deck.all_cards:
        if c.occupies_land_slot:
            continue
        curve[min(int(c.mana_value), 7)] += 1
    return dict(sorted(curve.items()))


def average_mana_value(deck: Deck) -> float:
    vals = [c.mana_value for c in deck.all_cards if not c.occupies_land_slot]
    return round(sum(vals) / len(vals), 2) if vals else 0.0


def count_color_sources(deck: Deck) -> dict[Color, int]:
    """Count land-slot cards that can produce each colour.

    Approximation: a land contributes to every colour in its identity. Refining
    this needs produced-mana data (MTGJSON ``producedMana``) rather than identity.
    """
    sources: Counter[Color] = Counter()
    for c in deck.all_cards:
        if not c.occupies_land_slot:
            continue
        for col in c.color_identity:
            sources[col] += 1
        if c.is_land and not c.color_identity and "any color" in c.oracle_text.lower():
            for col in deck.color_identity:
                sources[col] += 1
    return dict(sources)


def pip_requirements(deck: Deck) -> dict[Color, int]:
    """Heaviest single-card pip demand per colour, from mana costs."""
    heaviest: dict[Color, int] = {}
    for c in deck.all_cards:
        if c.occupies_land_slot:
            continue
        for col in Color:
            pips = c.mana_cost.count("{" + col.value + "}")
            if pips and pips > heaviest.get(col, 0):
                heaviest[col] = pips
    return heaviest


def required_sources(pips: int) -> int:
    """Sources wanted for a card with ``pips`` coloured pips.

    PROVISIONAL -- see module docstring.
    """
    return _PROVISIONAL_SOURCES.get(min(max(pips, 1), 3), 23)


@dataclass
class GeometryReport:
    role_counts: Counter[Role]
    curve: dict[int, int]
    avg_mana_value: float
    color_sources: dict[Color, int]
    source_shortfalls: dict[Color, tuple[int, int]] = field(default_factory=dict)
    template_deviations: dict[Role, tuple[int, tuple[int, int]]] = field(default_factory=dict)
    caveats: tuple[str, ...] = ()

    def summary(self) -> str:
        lines: list[str] = []
        lines.append(f"Average mana value: {self.avg_mana_value}")
        lines.append("Curve: " + ", ".join(f"{k}:{v}" for k, v in self.curve.items()))
        lines.append("Roles:")
        for role, n in sorted(self.role_counts.items(), key=lambda kv: kv[0].value):
            dev = self.template_deviations.get(role)
            flag = f"  <-- outside target {dev[1]}" if dev else ""
            lines.append(f"  {role.value:<18} {n}{flag}")
        if self.color_sources:
            lines.append("Colour sources:")
            for col, n in sorted(self.color_sources.items(), key=lambda kv: kv[0].value):
                short = self.source_shortfalls.get(col)
                flag = f"  <-- want {short[1]}" if short else ""
                lines.append(f"  {col.value:<18} {n}{flag}")
        for c in self.caveats:
            lines.append(f"! {c}")
        return "\n".join(lines)


def analyse(deck: Deck, template: Template | None = None) -> GeometryReport:
    template = template or template_for()
    counts = role_counts(deck)

    deviations: dict[Role, tuple[int, tuple[int, int]]] = {}
    for role, (lo, hi) in template.targets().items():
        n = counts.get(role, 0)
        if n < lo or n > hi:
            deviations[role] = (n, (lo, hi))

    sources = count_color_sources(deck)
    shortfalls: dict[Color, tuple[int, int]] = {}
    for col, pips in pip_requirements(deck).items():
        want = required_sources(pips)
        have = sources.get(col, 0)
        if have < want:
            shortfalls[col] = (have, want)

    caveats: list[str] = list(template.notes)
    if not SOURCES_TABLE_VERIFIED:
        caveats.append(CAVEAT)

    return GeometryReport(
        role_counts=counts,
        curve=mana_curve(deck),
        avg_mana_value=average_mana_value(deck),
        color_sources=sources,
        source_shortfalls=shortfalls,
        template_deviations=deviations,
        caveats=tuple(caveats),
    )
