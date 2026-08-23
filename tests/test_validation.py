from __future__ import annotations

from deckbuilder.models import Card, Color, Deck
from deckbuilder.roles import Role
from deckbuilder.validation import check_budget, validate, validate_names

from .conftest import basic, make_legal_deck

R, W, U = Color.R, Color.W, Color.U


def codes(result) -> set[str]:
    return {v.code for v in result.violations}


class TestSize:
    def test_legal_deck_passes(self, legal_deck):
        result = validate(legal_deck)
        assert result.ok, result.report()

    def test_99_cards_fails(self, legal_deck):
        legal_deck.mainboard.pop()
        assert "deck_size" in codes(validate(legal_deck))

    def test_101_cards_fails(self, legal_deck, commander):
        legal_deck.mainboard.append(Card(name="One Too Many", type_line="Sorcery"))
        assert "deck_size" in codes(validate(legal_deck))

    def test_no_commander_fails(self, legal_deck):
        legal_deck.commanders = []
        assert "no_commander" in codes(validate(legal_deck))


class TestCommander:
    def test_non_legendary_rejected(self, legal_deck):
        legal_deck.commanders = [Card(name="Grizzly Bears", type_line="Creature - Bear")]
        assert "illegal_commander" in codes(validate(legal_deck))

    def test_explicit_permission_accepted(self, legal_deck):
        legal_deck.commanders = [
            Card(
                name="Odd Planeswalker",
                type_line="Legendary Planeswalker",
                color_identity=frozenset({R, W}),
                oracle_text="Odd Planeswalker can be your commander.",
            )
        ]
        assert "illegal_commander" not in codes(validate(legal_deck))

    def test_two_commanders_without_partner_rejected(self, commander):
        deck = make_legal_deck(commander)
        second = Card(
            name="Unpaired Legend",
            type_line="Legendary Creature - Human",
            color_identity=frozenset({W}),
            oracle_text="Vigilance.",
        )
        deck.commanders.append(second)
        deck.mainboard.pop()
        result = validate(deck)
        assert "illegal_pairing" in codes(result)

    def test_partner_pairing_accepted(self, commander):
        deck = make_legal_deck(commander)
        deck.commanders.append(
            Card(
                name="Partnered Legend",
                type_line="Legendary Creature - Human",
                color_identity=frozenset({W}),
                oracle_text="Partner",
            )
        )
        deck.mainboard.pop()
        assert validate(deck).ok


class TestSingleton:
    def test_duplicate_nonbasic_rejected(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Spell 01", type_line="Sorcery", color_identity=frozenset({R})
        )
        assert "singleton" in codes(validate(legal_deck))

    def test_basic_lands_exempt(self, legal_deck):
        # 36 basics already share only two names; still legal.
        assert "singleton" not in codes(validate(legal_deck))

    def test_ignores_singleton_flag_exempt(self, legal_deck):
        relentless = Card(
            name="Relentless Rats",
            type_line="Creature - Rat",
            color_identity=frozenset({R}),
            ignores_singleton=True,
        )
        legal_deck.mainboard[0] = relentless
        legal_deck.mainboard[1] = relentless
        assert "singleton" not in codes(validate(legal_deck))


class TestColorIdentity:
    def test_off_identity_card_rejected(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Counterspell",
            mana_cost="{U}{U}",
            type_line="Instant",
            color_identity=frozenset({U}),
        )
        result = validate(legal_deck)
        assert "color_identity" in codes(result)

    def test_identity_not_cost_is_what_counts(self, legal_deck):
        """A colourless-cost card with a coloured ability is still off-identity."""
        legal_deck.mainboard[0] = Card(
            name="Sinister Sabotage Rock",
            mana_cost="{2}",
            type_line="Artifact",
            colors=frozenset(),
            color_identity=frozenset({U}),
            oracle_text="{U}: Draw a card.",
        )
        assert "color_identity" in codes(validate(legal_deck))

    def test_colorless_card_always_allowed(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Sol Ring", mana_cost="{1}", type_line="Artifact", color_identity=frozenset()
        )
        assert "color_identity" not in codes(validate(legal_deck))


class TestBansAndLanguage:
    def test_banned_card_rejected(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Black Lotus",
            type_line="Artifact",
            color_identity=frozenset(),
            banned_in_commander=True,
        )
        assert "banned" in codes(validate(legal_deck))

    def test_missing_english_printing_rejected(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Japanese Only Promo",
            type_line="Creature - Spirit",
            color_identity=frozenset({R}),
            has_english_printing=False,
        )
        assert "no_english_printing" in codes(validate(legal_deck))


class TestHallucinationGuard:
    def test_known_names_pass(self):
        assert validate_names(["Sol Ring", "Command Tower"], {"Sol Ring", "Command Tower"}).ok

    def test_invented_card_blocked(self):
        result = validate_names(["Sol Ring", "Dragonlord's Fabricated Edict"], {"Sol Ring"})
        assert not result.ok
        assert "unknown_card" in codes(result)
        assert "Dragonlord's Fabricated Edict" in result.violations[0].cards

    def test_empty_list_passes(self):
        assert validate_names([], set()).ok


class TestBudget:
    def test_within_budget_passes(self, legal_deck):
        assert check_budget(legal_deck, total_eur=1000, max_card_eur=100).ok

    def test_over_total_fails(self, legal_deck):
        result = check_budget(legal_deck, total_eur=10)
        assert "budget_total" in codes(result)

    def test_per_card_ceiling_fails(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Expensive Dual",
            type_line="Land",
            color_identity=frozenset({R}),
            roles=frozenset({Role.LAND}),
            price_eur=45.0,
        )
        result = check_budget(legal_deck, max_card_eur=20)
        assert "per_card_ceiling" in codes(result)

    def test_owned_cards_excluded_from_spend(self, legal_deck):
        for c in legal_deck.mainboard:
            object.__setattr__(c, "owned", True)
        object.__setattr__(legal_deck.commanders[0], "owned", True)
        assert legal_deck.total_price_eur() == 0.0

    def test_missing_price_is_warning_not_error(self, legal_deck):
        legal_deck.mainboard[0] = Card(
            name="Unpriced Card", type_line="Sorcery", color_identity=frozenset({R})
        )
        result = check_budget(legal_deck, total_eur=1000)
        assert result.ok
        assert "missing_price" in {v.code for v in result.warnings}
