from __future__ import annotations

import pytest

from deckbuilder.models import Card, Color, Deck
from deckbuilder.roles import Role

W, U, B, R, G = Color.W, Color.U, Color.B, Color.R, Color.G


def card(name: str, **kw) -> Card:
    return Card(name=name, **kw)


def basic(name: str, color: Color) -> Card:
    return Card(
        name=name,
        type_line="Basic Land",
        color_identity=frozenset({color}),
        roles=frozenset({Role.LAND}),
        price_eur=0.1,
    )


@pytest.fixture
def commander() -> Card:
    return Card(
        name="Test Dragonlord",
        mana_value=5.0,
        mana_cost="{3}{R}{W}",
        type_line="Legendary Creature - Dragon",
        colors=frozenset({R, W}),
        color_identity=frozenset({R, W}),
        oracle_text="Flying.",
        roles=frozenset({Role.THREAT}),
        price_eur=4.0,
    )


def make_legal_deck(commander: Card) -> Deck:
    """A structurally legal 100-card deck: commander + 63 spells + 36 lands."""
    mainboard: list[Card] = []
    for i in range(63):
        mainboard.append(
            Card(
                name=f"Spell {i:02d}",
                mana_value=float(i % 6 + 1),
                mana_cost="{" + str(i % 6 + 1) + "}",
                type_line="Sorcery",
                color_identity=frozenset({R}) if i % 2 else frozenset({W}),
                roles=frozenset({Role.THREAT}),
                price_eur=1.0,
            )
        )
    for i in range(18):
        mainboard.append(basic(f"Mountain {i:02d}", R))
    for i in range(18):
        mainboard.append(basic(f"Plains {i:02d}", W))
    return Deck(commanders=[commander], mainboard=mainboard)


@pytest.fixture
def legal_deck(commander: Card) -> Deck:
    return make_legal_deck(commander)
