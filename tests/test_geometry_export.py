from __future__ import annotations

import pytest

from deckbuilder import geometry
from deckbuilder.export import CommanderStyle, Printing, buy_list, to_enriched, to_plain
from deckbuilder.geometry import analyse, mana_curve, role_counts, template_for
from deckbuilder.models import Card, Color, Deck
from deckbuilder.roles import Role

R, W, U = Color.R, Color.W, Color.U


class TestTemplate:
    def test_aggro_runs_fewer_lands_than_control(self):
        assert template_for(strategy="aggro").lands[0] < template_for(strategy="control").lands[0]

    def test_high_removal_pod_adds_protection(self):
        base = template_for(removal_density="medium")
        hot = template_for(removal_density="high")
        assert hot.protection[0] > base.protection[0]
        assert any("removal" in n for n in hot.notes)

    def test_adjustments_are_explained(self):
        """Every template adjustment must be reported, not silent (FR-4b)."""
        assert template_for(strategy="combo", bracket=4).notes


class TestRoleCounts:
    def test_utility_land_not_double_counted(self):
        cmd = Card(name="Cmd", type_line="Legendary Creature - Elf", color_identity=frozenset({R}))
        util = Card(
            name="Bojuka Bog",
            type_line="Land",
            color_identity=frozenset(),
            roles=frozenset({Role.LAND, Role.UTILITY_LAND, Role.TARGETED_REMOVAL}),
        )
        deck = Deck(commanders=[cmd], mainboard=[util])
        counts = role_counts(deck)
        assert counts[Role.LAND] == 1
        assert counts[Role.UTILITY_LAND] == 1
        # The nonland role on a land must not inflate the removal count.
        assert counts[Role.TARGETED_REMOVAL] == 0

    def test_multirole_nonland_counts_in_each(self):
        cmd = Card(name="Cmd", type_line="Legendary Creature - Elf")
        solemn = Card(
            name="Solemn Simulacrum",
            type_line="Artifact Creature - Golem",
            roles=frozenset({Role.RAMP, Role.CARD_ADVANTAGE}),
        )
        counts = role_counts(Deck(commanders=[cmd], mainboard=[solemn]))
        assert counts[Role.RAMP] == 1
        assert counts[Role.CARD_ADVANTAGE] == 1


class TestCurve:
    def test_lands_excluded_from_curve(self, legal_deck):
        curve = mana_curve(legal_deck)
        assert sum(curve.values()) == 64  # 63 spells + commander, 36 lands excluded

    def test_high_costs_bucket_at_seven(self):
        cmd = Card(name="Cmd", type_line="Legendary Creature - Elf")
        fatty = Card(name="Big", mana_value=12.0, type_line="Creature - Eldrazi")
        assert mana_curve(Deck(commanders=[cmd], mainboard=[fatty]))[7] == 1


class TestManaBaseCaveat:
    def test_provisional_flag_is_false(self):
        """Guard against silently shipping guessed Karsten numbers."""
        assert geometry.SOURCES_TABLE_VERIFIED is False

    def test_report_carries_caveat_while_unverified(self, legal_deck):
        report = analyse(legal_deck)
        assert any("PROVISIONAL" in c for c in report.caveats)

    def test_shortfall_detected(self):
        cmd = Card(
            name="Cmd",
            type_line="Legendary Creature - Elf",
            color_identity=frozenset({U}),
        )
        hungry = Card(name="Deep Blue", mana_cost="{U}{U}{U}", mana_value=3.0, type_line="Instant")
        deck = Deck(commanders=[cmd], mainboard=[hungry])
        report = analyse(deck)
        assert U in report.source_shortfalls


class TestExport:
    def test_plain_format_is_qty_then_name(self, legal_deck):
        out = to_plain(legal_deck)
        assert "Commander" in out
        assert "1 Test Dragonlord" in out
        assert "1 Spell 00" in out

    def test_plain_has_no_set_codes(self, legal_deck):
        assert "(" not in to_plain(legal_deck)

    def test_line_count_matches_deck_size(self, legal_deck):
        body = [
            ln
            for ln in to_plain(legal_deck).splitlines()
            if ln.strip() and ln not in ("Commander", "Deck")
        ]
        assert len(body) == 100

    def test_enriched_includes_printing(self, legal_deck):
        printings = {"Test Dragonlord": Printing("dtk", "218")}
        out = to_enriched(legal_deck, printings)
        assert "1 Test Dragonlord (DTK) 218" in out

    def test_inline_tag_style(self, legal_deck):
        out = to_plain(legal_deck, style=CommanderStyle.INLINE_TAG)
        assert "1 Test Dragonlord *CMDR*" in out

    def test_backtick_style(self, legal_deck):
        out = to_plain(legal_deck, style=CommanderStyle.BACKTICK)
        assert "1 Test Dragonlord `Commander`" in out


class TestBuyList:
    def test_owned_cards_excluded(self, legal_deck):
        object.__setattr__(legal_deck.mainboard[0], "owned", True)
        names = [n for n, _ in buy_list(legal_deck)[0]]
        assert legal_deck.mainboard[0].name not in names

    def test_sorted_most_expensive_first(self, legal_deck):
        rows, total = buy_list(legal_deck)
        prices = [p or 0.0 for _, p in rows]
        assert prices == sorted(prices, reverse=True)
        assert total > 0
