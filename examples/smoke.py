"""End-to-end demo: brief -> validation -> geometry -> export.

Run with: PYTHONPATH=src python3 examples/smoke.py
Uses a synthetic deck, so it needs no network and no card database."""
from deckbuilder.models import Card, Color, Constraint, Deck, DeckBrief, PodProfile, Strength
from deckbuilder.roles import Role
from deckbuilder import validation, geometry, export

R, W, U = Color.R, Color.W, Color.U

cmd = Card(name="Bruna, Light of Alabaster", mana_value=6.0, mana_cost="{4}{W}{W}",
           type_line="Legendary Creature - Angel", color_identity=frozenset({W}),
           oracle_text="Flying, vigilance.", roles=frozenset({Role.THREAT}), price_eur=3.5)

main = []
for i in range(63):
    main.append(Card(name=f"Card {i:02d}", mana_value=float(i % 5 + 1),
                     mana_cost="{" + str(i % 5 + 1) + "}{W}",
                     type_line="Enchantment", color_identity=frozenset({W}),
                     roles=frozenset({[Role.RAMP, Role.CARD_ADVANTAGE, Role.THREAT,
                                       Role.TARGETED_REMOVAL, Role.PROTECTION][i % 5]}),
                     price_eur=round(0.5 + i * 0.4, 2), owned=(i % 4 == 0)))
for i in range(35):
    main.append(Card(name=f"Plains {i:02d}", type_line="Basic Land",
                     color_identity=frozenset({W}), roles=frozenset({Role.LAND}), price_eur=0.1))
main.append(Card(name="Bojuka Bog", type_line="Land", color_identity=frozenset(),
                 roles=frozenset({Role.LAND, Role.UTILITY_LAND}), price_eur=0.4))

deck = Deck(commanders=[cmd], mainboard=main)

brief = DeckBrief(commander=cmd.name, budget_total_eur=400.0, max_card_eur=30.0,
    pod=PodProfile(name="tuesday-group", removal_density="high", target_bracket=3),
    constraints=[
        Constraint("colour_forbid", U, Strength.HARD, source_phrase="I hate blue"),
        Constraint("theme", "angels", Strength.SOFT, weight=0.7),
    ])

print("=== Constraint interpretation (echoed for confirmation) ===")
for line in brief.interpretation():
    print("  " + line)

print("\n=== Legality ===")
print(validation.validate(deck).report())

print("\n=== Budget ===")
print(validation.check_budget(deck, total_eur=brief.budget_total_eur,
                              max_card_eur=brief.max_card_eur).report())

print("\n=== Geometry ===")
tpl = geometry.template_for(bracket=3, strategy="midrange",
                            removal_density=brief.pod.removal_density)
print(geometry.analyse(deck, tpl).summary())

print("\n=== Export (first 6 lines) ===")
print("\n".join(export.to_plain(deck).splitlines()[:6]))

print("\n=== Buy list (head) ===")
print("\n".join(export.buy_list_report(deck, price_date="2026-08-23").splitlines()[:6]))
rows, total = export.buy_list(deck)
print(f"...\n{len(rows)} to buy, EUR {total:.2f} (owned excluded)")
