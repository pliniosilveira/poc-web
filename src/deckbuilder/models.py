"""Domain models.

Deliberately plain dataclasses: the whole validation and geometry layer is pure
logic over these, which is what lets it be tested without network access.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .roles import LAND_ROLES, Role


class Color(str, Enum):
    W = "W"
    U = "U"
    B = "B"
    R = "R"
    G = "G"

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return self.value


class Strength(str, Enum):
    """How binding a constraint is.

    Requirements FR-1 / OQ-2: strength is declared per constraint by the user.
    Nothing is globally hard or soft -- "no blue" can be a dealbreaker on one
    deck and a mild lean on the next.
    """

    HARD = "hard"
    SOFT = "soft"


@dataclass(frozen=True)
class Constraint:
    """A single user requirement, with user-declared strength.

    ``weight`` is only meaningful for SOFT constraints; it sets how expensive a
    violation is relative to other soft constraints.
    """

    type: str
    value: object
    strength: Strength = Strength.SOFT
    weight: float = 1.0
    #: Verbatim phrasing this was inferred from, so the tool can echo its
    #: interpretation back for confirmation (FR-1).
    source_phrase: str | None = None

    @property
    def is_hard(self) -> bool:
        return self.strength is Strength.HARD


@dataclass(frozen=True)
class Card:
    """A single printing-agnostic card, with the fields the engine needs.

    ``color_identity`` is the field that matters for Commander legality -- not
    ``colors``. Conflating them is the classic silent deckbuilding bug, so they
    are kept distinct here and validation only ever reads identity.
    """

    name: str
    mana_value: float = 0.0
    mana_cost: str = ""
    type_line: str = ""
    colors: frozenset[Color] = frozenset()
    color_identity: frozenset[Color] = frozenset()
    oracle_text: str = ""
    roles: frozenset[Role] = frozenset()
    price_eur: float | None = None
    #: True when at least one English printing exists (hard requirement).
    has_english_printing: bool = True
    is_game_changer: bool = False
    banned_in_commander: bool = False
    #: Set by the data layer from the card's own rules text, not inferred here.
    ignores_singleton: bool = False
    owned: bool = False

    @property
    def is_land(self) -> bool:
        return "land" in self.type_line.lower()

    @property
    def is_basic_land(self) -> bool:
        return "basic land" in self.type_line.lower()

    @property
    def is_legendary_creature(self) -> bool:
        low = self.type_line.lower()
        return "legendary" in low and "creature" in low

    @property
    def occupies_land_slot(self) -> bool:
        return self.is_land or bool(self.roles & LAND_ROLES)

    def can_be_commander(self) -> bool:
        """Legal commander: legendary creature, or explicitly permitted."""
        if self.is_legendary_creature:
            return True
        return "can be your commander" in self.oracle_text.lower()


@dataclass
class Deck:
    """A Commander deck: 1-2 commanders plus the rest of the 100."""

    commanders: list[Card] = field(default_factory=list)
    mainboard: list[Card] = field(default_factory=list)

    @property
    def all_cards(self) -> list[Card]:
        return [*self.commanders, *self.mainboard]

    @property
    def size(self) -> int:
        return len(self.all_cards)

    @property
    def color_identity(self) -> frozenset[Color]:
        """Union of the commanders' identities -- the deck's legal colour space."""
        ident: frozenset[Color] = frozenset()
        for c in self.commanders:
            ident |= c.color_identity
        return ident

    def total_price_eur(self, *, owned_are_free: bool = True) -> float:
        total = 0.0
        for c in self.all_cards:
            if owned_are_free and c.owned:
                continue
            total += c.price_eur or 0.0
        return round(total, 2)


@dataclass
class PodProfile:
    """The playgroup this deck is calibrated for.

    Scope is a single pod (OQ-7), but stored as a named record so multi-pod
    support later is a loading change rather than a schema migration.
    """

    name: str
    typical_players: int = 4
    target_bracket: int = 3
    removal_density: str = "medium"  # low | medium | high
    game_length: str = "medium"  # short | medium | long
    known_archetypes: list[str] = field(default_factory=list)
    house_rules: list[str] = field(default_factory=list)
    banned_by_social_contract: list[str] = field(default_factory=list)


@dataclass
class DeckBrief:
    """Resolved intent for one build. Saved alongside output for reproducibility."""

    commander: str | None = None
    constraints: list[Constraint] = field(default_factory=list)
    pod: PodProfile | None = None
    budget_total_eur: float | None = None
    max_card_eur: float | None = None
    use_collection: bool = True
    spice: float = 0.0  # 0.0 = strongest build (default, OQ-6)

    def hard(self) -> list[Constraint]:
        return [c for c in self.constraints if c.is_hard]

    def soft(self) -> list[Constraint]:
        return [c for c in self.constraints if not c.is_hard]

    def forbidden_colors(self, *, only_hard: bool = True) -> frozenset[Color]:
        out: set[Color] = set()
        for c in self.constraints:
            if c.type != "colour_forbid":
                continue
            if only_hard and not c.is_hard:
                continue
            val = c.value
            out.update(val if isinstance(val, (list, set, frozenset, tuple)) else [val])
        return frozenset(out)

    def interpretation(self) -> list[str]:
        """Human-readable echo of how each constraint was read (FR-1)."""
        return [
            f"{c.type}={c.value!r} -> {c.strength.value}"
            + (f" (weight {c.weight})" if not c.is_hard else "")
            for c in self.constraints
        ]
