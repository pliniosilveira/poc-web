"""Card role taxonomy.

This is a FIXED INTERFACE (requirements OQ-2, resolved). The scoring engine,
template targets and geometry report all key off these names. Changes must be
additive -- renaming or removing a role is a breaking change.
"""

from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    """A functional role a card fills in a deck.

    Cards may hold several roles (Beast Within is targeted removal *and* ramp
    for an opponent's benefit; Solemn Simulacrum is ramp *and* card advantage).
    Template accounting must not double-count -- see geometry.role_counts.
    """

    RAMP = "ramp"
    CARD_ADVANTAGE = "card_advantage"
    TARGETED_REMOVAL = "targeted_removal"
    MASS_REMOVAL = "mass_removal"
    PROTECTION = "protection"
    RECURSION = "recursion"
    TUTOR = "tutor"
    THREAT = "threat"
    WINCON = "wincon"
    SYNERGY = "synergy"
    UTILITY_LAND = "utility_land"
    LAND = "land"

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return self.value


#: Sub-classifications. Optional refinement, not part of the fixed interface --
#: these may be extended freely.
SUBROLES: dict[Role, tuple[str, ...]] = {
    Role.RAMP: ("rock", "land_ramp", "dork", "ritual"),
    Role.CARD_ADVANTAGE: ("repeatable", "burst", "impulse"),
    Role.TARGETED_REMOVAL: (
        "creature",
        "artifact",
        "enchantment",
        "graveyard",
        "planeswalker",
        "flexible",
    ),
    Role.MASS_REMOVAL: ("symmetric", "one_sided"),
    Role.TUTOR: ("unrestricted", "narrow"),
}

#: Roles that occupy a land slot. Counted against the mana base, not the
#: nonland template, so that utility lands are not double-charged.
LAND_ROLES: frozenset[Role] = frozenset({Role.LAND, Role.UTILITY_LAND})
