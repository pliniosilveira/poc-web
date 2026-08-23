# Requirements — MTG Commander Deckbuilding Assistant

**Status:** Draft v0.2 — 7 of 8 open questions resolved
**Owner:** Plinio
**Date:** 17 August 2026

---

## 1. Problem statement

Deckbuilding is the part of Magic I enjoy least. It requires holding a large amount of context in my head simultaneously — the current metagame, what my playgroup does, what cards exist, what things cost, and whether the resulting 100 cards actually function as a deck — and then doing hours of tedious cross-referencing.

I want a tool I can talk to in natural language about what I want, which then does that work and hands me a decklist I can import and play.

**The core insight:** the hard part is not *finding good cards*. EDHREC already does that. The hard part is **reconciling many soft, conflicting, personal constraints** — "I hate blue", "my pod plays lots of removal", "keep it under €150", "I want dragons" — against hard structural requirements, and producing something coherent. That reconciliation is what this tool exists to do.

---

## 2. Goals and non-goals

### 2.1 Goals

| # | Goal |
|---|---|
| G1 | Turn a natural-language brief into a legal, coherent, importable 100-card Commander deck |
| G2 | Respect personal preferences (colours, themes, playstyle) as first-class constraints, not afterthoughts |
| G3 | Calibrate deck power to a specific playgroup, not to an abstract average |
| G4 | Stay within a budget in EUR, and prefer cards I already own |
| G5 | Explain *why* each card is in the deck, so I can trust and learn from the output |
| G6 | Be genuinely interactive — ask me questions rather than guessing |
| G7 | Produce the **strongest** deck the constraints allow — with the ability to ask for something different when I want it |

### 2.2 Non-goals (v1)

- Formats other than Commander/EDH
- Playtesting, simulation, or goldfishing the deck
- Buying cards, or integrating with any shopping cart
- Multiplayer/shared accounts — this is a single-user tool
- Real-time price tracking or arbitrage
- Custom/proxy card generation *(also the single most legally dangerous category — see §9)*

### 2.3 On optimisation vs. distinctiveness

**Default behaviour: build the strongest deck the constraints allow.** Deviation from the consensus is available on request, not applied by default.

This is a deliberate decision, and it's worth being clear about the tradeoff it accepts. Feeding EDHREC's top cards into an optimiser tends to reproduce the consensus list, and a tool that only ever does that adds little over a one-click download. The resolution here is **not** to force artificial deviation:

- **What makes a deck mine is the constraint set, not randomness.** Colours, themes, pod calibration, bracket, and budget already pull the output away from the generic list — that's a *principled* deviation rather than noise. A €120 Bracket-3 dragons deck built for a removal-heavy pod is not the EDHREC average, even when every individual pick is locally optimal.
- **Deviation is opt-in.** When I want something spicier, I ask (FR-9).
- **But the tool must still show me how conventional the result is.** The overlap metric stays — as *information*, not as a constraint I never asked for.

> **The requirement this leaves behind:** the tool must be *capable* of deviating, and must *tell me* when it hasn't. It must not silently mistake "the consensus list" for "the answer to my question."

---

## 3. Decisions already made

| Decision | Choice | Rationale |
|---|---|---|
| **Form factor** | Hybrid — Claude Skill/agent first, web UI later | Conversation is the interface; defer UI until the deckbuilding logic is actually good |
| **Budget model** | Total EUR cap + per-card ceiling + owned-collection awareness | All three; they interact |
| **Power vocabulary** | Official Commander Brackets 1–5 | Machine-readable, and shared language with the pod |
| **Persistence** | Yes — named pod profiles + preferences | Deck N+1 should be cheaper to build than deck N |
| **Currency / language** | EUR, English printings only | Non-negotiable |
| **Constraint strength** | User-declared per constraint — nothing is globally hard or soft | The same preference is a dealbreaker on one deck and a lean on the next (§FR-1) |
| **Function taxonomy** | §4a taxonomy accepted as specified | Confirmed — 12 roles, multi-role cards allowed |
| **Proxies** | No — paper cards only | Budget is a **real** constraint, not advisory. Cost optimisation genuinely matters |
| **Out-of-colour suggestions** | Permitted — surface, never override | Tool may show an excellent commander outside stated colours, once, and must respect the answer (§FR-2) |
| **Optimisation default** | Strongest build; deviation on request | Deterministic by default. Overlap-with-consensus reported as information, never enforced (§FR-9) |
| **Pod scope** | One pod | No profile-switching UX. Still stored as a named record for cheap extensibility (§FR-12) |
| **Explanation depth** | Terse by default, depth on request | Deliver first; don't volunteer principles unprompted (§FR-8) |

---

## 4. Users and context

Single user (me). Based in Spain, buys via Cardmarket, plays paper Commander in a recurring pod. Comfortable with technical tooling. Wants to spend time *playing*, not researching.

---

## 5. Functional requirements

### FR-1 — The Deck Brief (input model)

The tool accepts an unstructured natural-language brief and resolves it into a structured **Deck Brief**. All fields optional at input; the tool elicits what's missing (FR-3).

```yaml
commander:            # optional — if absent, trigger FR-2
partner_or_background: # optional
colours:
  want:   [R, W]
  forbid: [U]         # "I hate blue" — see hard/soft distinction below
themes:     ["dragons"]
playstyle:  "aggressive, wide board, combat-focused"
bracket:    3         # target Commander Bracket 1–5
pod_profile: "tuesday-group"   # reference to saved profile
budget:
  total_eur:     150
  max_card_eur:  20
  use_collection: true
excludes:   ["Cyclonic Rift"]   # cards I never want
must_include: ["Dragonlord Atarka"]  # pet cards
```

#### Constraint strength — user-declared, per constraint

**Every constraint carries an explicit strength, and I choose it.** There is no global rule that colour dislikes (or any other preference) are always hard or always soft — the same preference can be a dealbreaker on one deck and a mild lean on the next.

```yaml
constraints:
  - { type: colour_forbid, value: U,        strength: hard }
  - { type: colour_want,   value: [R, W],   strength: soft, weight: 0.7 }
  - { type: theme,         value: dragons,  strength: hard }
  - { type: card_exclude,  value: "Cyclonic Rift", strength: hard }
  - { type: budget_total,  value: 150,      strength: hard }
```

Semantics:

| Strength | Meaning |
|---|---|
| `hard` | Inviolable. A candidate deck or commander that breaches it is rejected outright, never surfaced |
| `soft` | Weighted preference. Tradeable against other soft constraints; `weight` sets how expensive it is to violate |

**Requirement:** the tool must **infer a sensible default strength from my phrasing, then echo its interpretation back for confirmation** before building. Natural language carries the signal — *"I hate blue"* and *"absolutely no blue"* and *"I'd rather avoid blue"* are three different strengths — but the tool must never silently guess. A one-line confirmation is enough: *"Treating no-blue as hard and dragons as soft — correct?"*

**Requirement:** I can change any constraint's strength mid-conversation (*"actually, make the budget soft"*) and the tool re-evaluates without restarting.

**Requirement:** when a `hard` constraint is what's blocking an otherwise excellent option, the tool must **say so once** — *"the strongest fit here is a blue commander, which you've ruled out; want me to show it anyway?"* — and then respect my answer. Surfacing the cost of a constraint is not the same as overriding it.

**Requirement:** the final output lists every constraint and how it was treated, so I can see what drove the result.

### FR-2 — Commander selection flow

When no commander is specified, the tool proposes **3–5 candidates** and for each gives:

- Colour identity and typical deck archetypes it supports
- **What it's good at** and **what it's bad at** (honest weaknesses, not marketing)
- Playstyle/feel, and typical game length
- Rough budget floor for a functional build
- Bracket range it naturally sits in
- Why *this* candidate given my stated brief

**Requirement:** candidates must be *diverse* — not five variations of the same strategy. Include at least one "safe obvious pick" and at least one "you might not have considered this".

**Requirement:** I can reject all and ask for more, or ask follow-up questions about any candidate, before committing.

#### Out-of-colour candidates

**The tool may surface a commander that violates a stated colour preference when the fit is genuinely excellent** — but as a clearly-labelled aside, not mixed in with the compliant candidates.

Rules:

- Present it **separately and labelled**, e.g. *"Outside your colours, but worth a look:"* — never silently included in the main list
- Say **what specifically makes it a better fit** than the compliant options, in one line
- Offer it **once per deck build**. If I decline, drop it and don't re-raise
- If the violated constraint is `hard`, this is the *only* circumstance in which an out-of-colour option appears at all

This is deliberately the same mechanism as the hard-constraint cost disclosure in FR-1: **surfacing the price of a constraint, never overriding it.**

### FR-3 — Interactive elicitation

After the commander is fixed, the tool asks **sequenced, one-at-a-time** questions to fill gaps — never a wall of forms.

Ordering principle: **ask what most constrains the search first.** Bracket and budget prune the card pool far more than "do you like tokens", so they come first.

**Requirement:** the tool must be willing to say *"I have enough to build — want me to go, or keep refining?"* rather than interrogating indefinitely.

**Requirement:** every question must be answerable in free text; no forced multiple choice.

### FR-4 — Deck geometry model

This is the "math/geometry" from my brief, made explicit. The tool composes to a **template**: a target count per functional role, adjusted for commander, strategy and bracket.

#### 4a. Function taxonomy

Every card is classified into one or more roles. This is the backbone of the whole engine.

**Status: confirmed.** The taxonomy below is accepted as specified and is now a fixed interface — the scoring engine (FR-5), template targets (§4b) and geometry report (FR-11) all key off these role names. Changing it later is a breaking change, so additions should be additive.

| Role | Notes |
|---|---|
| Ramp | split: mana rocks / land ramp / dorks / rituals |
| Card advantage | split: repeatable draw / burst draw / impulse |
| Targeted removal | split by what it answers: creature / artifact / enchantment / graveyard / planeswalker |
| Mass removal | board wipes, split symmetric vs one-sided |
| Protection | counterspells, hexproof grants, indestructible, fogs |
| Recursion | self-recursion, graveyard value |
| Tutors | split: unrestricted / narrow — **bracket-relevant** |
| Threats / payoffs | the cards that actually win |
| Wincons | explicit combo or finisher lines |
| Synergy / theme | tribal payoffs, engine pieces |
| Utility lands | counted separately from mana base |
| Lands | the mana base |

**Requirement:** a card can hold multiple roles, and the tool must not double-count it when checking template targets.

#### 4b. Baseline template

Starting point for a mid-power (Bracket 3) deck, to be tuned per strategy:

| Role | Baseline count |
|---|---|
| Lands | 36–38 (fewer with MDFCs / low curve) |
| Ramp | 10–12 |
| Card advantage | 8–12 |
| Targeted removal | 5–8 |
| Mass removal | 2–4 |
| Protection | 3–5 |
| Threats + synergy | remainder |

**Requirement:** these are *defaults, not laws*. An aggressive low-curve deck wants fewer lands and less ramp; a control deck wants more. The tool must adjust and **say what it adjusted and why**.

#### 4c. Mana base math

**Requirement:** colour source counts must be computed, not guessed. The standard approach is Frank Karsten's hypergeometric analysis — for a given number of coloured pips in a cost and a target turn, there's a minimum number of sources needed for acceptable casting probability.

> **[NEEDS SOURCING]** I have not verified the exact Karsten tables. Before implementation, pull the actual numbers from his published work. The [ScrollVault Mana Base Calculator](https://scrollvault.net/) states it implements these formulas and may be a useful cross-check. **Do not ship guessed numbers here** — this is the one part of the deck where being wrong is silently punishing.

**Requirement:** the tool reports, per colour, sources present vs sources needed, and flags shortfalls.

**Requirement:** land *types* are specified, not just a count — basics, duals, fetches, utility lands, MDFCs — with the tradeoff between utility and untapped consistency made explicit. Budget interacts heavily here (the mana base is usually where the money goes).

#### 4d. Curve

**Requirement:** report the mana curve and compare it against a target profile derived from strategy and bracket. Flag if top-heavy relative to ramp available.

### FR-5 — Card selection and scoring

Each candidate card receives a score composed of:

- **Synergy** with commander and stated themes
- **Metagame signal** — EDHREC rank/saltiness (via MTGJSON), combo membership (Commander Spellbook)
- **Pod fit** — e.g. pod plays heavy removal → weight resilience and recursion up, fragile engines down
- **Preference alignment** — themes I asked for, colours I like
- **Cost efficiency** — value per EUR, given budget pressure
- **Ownership** — cards I already own get a meaningful bonus

**Requirement:** weights must be **inspectable and adjustable**. If I disagree with the deck, I should be able to see which weight caused it.

**Requirement:** the tool must handle the **pod-fit → card-choice** mapping explicitly. "Lots of removal in my pod" should produce a *specific, statable* adjustment (more redundancy, cheaper threats, protection, recursion) — not vague vibes.

### FR-6 — Legality and validation

**This was missing from my original brief and is non-negotiable.** The deck is worthless if it's illegal.

Hard validation, must pass before output:

- [ ] Exactly 100 cards including commander (98 + 2 with partners/background)
- [ ] Singleton, except basic lands and cards that state otherwise
- [ ] Every card within the commander's **colour identity** (identity, not mana cost — a common and embarrassing error)
- [ ] No cards on the Commander banned list
- [ ] Commander is a legal commander (legendary creature, or explicitly permitted)
- [ ] Partner / Background / Friends-forever pairings valid
- [ ] All cards have an English printing available *(my hard requirement)*

**Requirement:** validation failures block output. No "here's your deck, but…".

**Requirement:** the banned list and Game Changers list must come from a live source, not be hardcoded. Scryfall's `is:gamechanger` and `legal:commander` predicates cover both.

### FR-7 — Budget and collection

**No proxies — paper cards only.** This makes budget a *real* constraint rather than an advisory number, and it raises the stakes on cost optimisation considerably: every expensive staple the tool recommends is money I actually have to spend. Two consequences that should shape the engine:

- **Cost efficiency is a genuine optimisation target**, not a tiebreaker. Finding the €4 card that does 85% of the €45 card's job is a core function of this tool, not a nicety
- **The mana base is where this bites hardest.** Optimal mana bases are dominated by expensive duals and fetches. Expect the budget-vs-consistency tradeoff in §4c to be the single most consequential compromise in most builds, and require the tool to be explicit about what the cheaper mana base costs in practice

Requirements:

- Track running total in **EUR**, from Scryfall's `prices.eur` field (see §8)
- Enforce per-card ceiling as a hard filter
- Enforce total budget as a hard constraint, with the tool trading down where needed
- Import owned collection (Moxfield / Archidekt / CSV) and prefer owned cards
- **Output must separate "cards you own" from "cards to buy", with a buy-list and its total**

**Requirement:** when budget forces a compromise, say so explicitly — *"the ideal card here is X at €45; I used Y at €4, which costs you about 15% of the effect."*

**Requirement:** prices must be timestamped in the output. Prices go stale within 24 hours.

### FR-8 — Explainability

**Stance: deliver first, explain lightly, teach on demand.** The primary job is handing me a deck, not running a deckbuilding course. Explanation should be present but compact — enough to trust the output and play it correctly, not enough to slow the process down.

**Requirement:** every card carries a **one-line** rationale, tagged with its role. One line, not a paragraph.

**Requirement:** the deck as a whole gets a **short** summary: the game plan, how it wins, its main weakness, and how it's calibrated to my pod. Target a few sentences, not an essay.

**Requirement:** the tool must state its **uncertainties** — cards it was unsure about, slots it considers weak, and where it made a judgement call. This stays mandatory even under the compact-by-default stance, because it's what tells me where to look.

**Requirement:** deeper explanation is available **on request and only on request** — *"why not X instead?"*, *"explain the mana base"*, *"what's the theory behind this ramp count?"*. The tool should not volunteer the underlying principles unprompted.

> If I don't understand the deck, I'll play it badly and blame the tool. But an output that explains everything is one I'll stop reading — so the default is terse, with depth one question away.

### FR-9 — Optimisation strength and the spice dial

Implements §2.3.

**Default: strongest build.** Given a constraint set, the tool optimises for deck strength. It does not inject variety unasked.

**Requirement:** builds are **deterministic by default** — the same Deck Brief produces the same deck. Predictability is the default behaviour; variation is something I invoke.

**Requirement:** report **overlap percentage against the EDHREC consensus list** for that commander, on every build. This is *informational* — it does not gate or alter the output. A 90% overlap on a strongest-build request is a correct result, not a failure; I just want to know.

**Requirement:** support an explicit, user-invoked **spice dial** — *"give me something spicier"*, *"avoid the obvious picks"*, *"surprise me in 10 slots"*. When invoked, the tool must state **what it gave up** in exchange, since by definition it is now not building the strongest deck.

**Requirement:** support *"show me alternatives for this slot"* — ranked options with their tradeoffs — as the fine-grained version of the same idea. This is the mechanism I'll reach for most often, and it's more useful than a global dial.

**Requirement:** any deck must be reproducible on demand from its saved Deck Brief (see FR-11).

### FR-10 — Refinement loop

The first output is a draft, never final. Supported operations:

- "Swap out these 5 cards"
- "Make it €50 cheaper"
- "Too slow — lower the curve"
- "More dragons"
- "Why did you include X?"
- "What are the 5 cards you'd add with another €100?"
- "Rebuild this at Bracket 4"

**Requirement:** refinements are **incremental** — a small request must not silently rebuild the whole deck. Show a diff.

### FR-11 — Output and export

**Primary artifact:** plain-text decklist, maximally portable.

The safest interchange format is quantity + card name, one per line — deliberately minimal, because site-specific syntax doesn't transfer:

```
1 Sol Ring
1 Arcane Signet
1 Command Tower
```

**Requirement:** commander must be clearly designated. Archidekt supports backtick category tags (`` 1 Sol Ring `Maybeboard` ``).

> **[NEEDS VERIFICATION]** The exact commander-designation syntax (`*CMDR*` and variants) and set-code/collector-number handling differ between Moxfield and Archidekt, and I could not confirm them from primary documentation. **Test empirically against both sites before locking the export format.** → **OQ-4.**

**Requirement:** offer both a *plain* export (names only, maximum compatibility) and an *enriched* export (with set codes for specific printings, for exact price matching).

**Secondary artifacts:**
- Buy list with EUR total and Cardmarket links (`purchase_uris`)
- Deck summary and per-card rationale (markdown)
- Geometry report: curve, role counts, colour sources vs required
- The Deck Brief that produced it, saved for reproducibility

### FR-12 — Persistence

Stored as version-controllable files (not a database) in v1:

- **Pod profile** — **one pod.** Playgroup size, typical bracket, known strategies, removal density, average game length, house rules
- **Preferences** — colour likes/dislikes, themes, playstyle, cards I never want, pet cards
- **Collection** — owned cards, refreshable from Moxfield/Archidekt export
- **Deck history** — past briefs and outputs, so I can iterate on old decks

**Single pod — simplifications this allows:** no profile-switching UI, no profile selection step in the conversation, no `pod_profile` reference needed in the Deck Brief. The pod is simply ambient context loaded on every build.

**Requirement:** even so, store the pod as a **named record in its own file** rather than inlining its attributes into a global config. Multi-pod support is then a loading change rather than a schema migration — cheap insurance against the one thing most likely to change here.

---

## 6. The pod model

This deserves its own section because it's the most distinctive part of the tool and the least well-specified in my original brief.

**Scope: one pod** (see FR-12). The model below describes that single profile.

A **pod profile** captures:

| Attribute | Example | Effect on deckbuilding |
|---|---|---|
| Typical player count | 4–6 | More players → more removal aimed at you, longer games, favour resilience and card advantage |
| Table size / game length | "long games at big tables" | Favour value engines over fast aggression |
| Removal density | "lots of removal" | Redundancy, protection, recursion; avoid all-in single threats |
| Known archetypes | "one player always combos" | Need interaction, maybe a fast clock |
| Target bracket | 3 | Game Changer budget, tutor density, fast mana allowance |
| House rules | "no infinite combos" | Hard exclusion filter |
| Social contract | "we don't land-destroy" | Hard exclusion filter |

**Requirement:** each pod attribute must map to a **stated, concrete** deckbuilding adjustment. If an attribute doesn't change the output, it shouldn't be collected.

---

## 7. Non-functional requirements

| # | Requirement |
|---|---|
| NFR-1 | A full deck build should complete in a timeframe that keeps the conversation feeling live — target under ~2 minutes |
| NFR-2 | Card data cached locally; no live API call per card lookup |
| NFR-3 | Work offline against cached data for everything except pricing |
| NFR-4 | All data-source terms respected (see §8) — this is a **hard** requirement |
| NFR-5 | Collection and pod data stay local; nothing personal transmitted to third parties |
| NFR-6 | Every output states the data snapshot date it was built from |

---

## 8. Data sources and integration

### 8.1 ⚠️ Cardmarket — blocked, and the workaround

**Cardmarket is not accepting new API applications.** Their [API help page](https://help.cardmarket.com/en/cardmarket-api) states plainly: *"Currently, we are not accepting applications for access to the Cardmarket API."*

**This blocks the pricing requirement as originally written.** The workaround is clean:

> **Scryfall's card objects already carry `prices.eur`, `eur_foil` and `eur_etched`** — Cardmarket-derived EUR pricing, with no API application needed. Cards also carry a `lang` field (`en` for English) and `purchase_uris` linking to the Cardmarket listing.

**This satisfies both hard requirements — EUR, and English-only — through a single source I already need.** Cardmarket remains the *destination* for buying; it's just not the data source.

**Requirement:** prices are refreshed at least daily and timestamped. Scryfall states prices are *"dangerously stale after 24 hours"*.

### 8.2 Source map

| Need | Source | Licence / terms |
|---|---|---|
| Card data, images, EUR prices, legality, `is:gamechanger` | **Scryfall** | Usage guidelines — no formal licence |
| Bulk card data, `edhrecRank`, `edhrecSaltiness`, offline DB | **MTGJSON** | MIT |
| Combos, `/find-my-combos`, `/estimate-bracket` | **Commander Spellbook** | MIT, public API |
| Decklist parsing from Moxfield/Archidekt URLs | **Commander Spellbook** `/card-list-from-url` | MIT |
| cEDH reference decks (if targeting Bracket 5) | **cEDH Decklist Database** | MIT |
| Comprehensive Rules | **WotC** TXT | — |

**Note:** EDHREC has no API and its ToS forbids automated queries. The legitimate route to its signal is MTGJSON's `edhrecRank`/`edhrecSaltiness` fields. **The tool must not scrape EDHREC.**

### 8.3 Obligations that are requirements, not suggestions

- [ ] Send a real `User-Agent` naming the app and version on every Scryfall request
- [ ] Rate-limit Scryfall: **2/sec** for search-class endpoints, 10/sec otherwise
- [ ] Resolve bulk-data `download_uri` at runtime — **URLs rotate daily**
- [ ] Never paywall or gate access to the data
- [ ] Ship the exact WotC Fan Content Policy disclaimer
- [ ] Preserve copyright and artist credit on any card image displayed
- [ ] Credit Topdeck.gg visibly **if** its API is used

---

## 9. Legal position

**This tool is in the safe category.** A deckbuilder that outputs a text list is materially different from a playable game client. The WotC Fan Content Policy's sharpest clause — *"Don't use Wizards' IP in other games… regardless of whether it is distributed for free"* — does not apply to a deckbuilding assistant.

Confirmed enforcement precedent clusters entirely on tools producing **printable or counterfeit card artifacts** (Card Conjurer, MTG Print). No takedowns found against data libraries or read-only tools.

**Constraints that follow:**
- Free access — no paywall, no required signup, no subscription
- Donations and ads permitted; selling the tool is not
- Ship the disclaimer verbatim
- Never generate printable card images → *this is why proxy generation is an explicit non-goal*

---

## 10. Success criteria

**How do we know this works?** Without this, the project has no definition of done.

### Automated

- 100% of output decks pass legality validation (§FR-6)
- 100% respect the budget cap and per-card ceiling
- Colour sources meet computed requirements for ≥95% of cards in the deck
- Role counts fall within tolerance of the template
- Commander Spellbook's `/estimate-bracket` returns the target bracket ±1

### Human — the real test

- **Would I actually sleeve this up and play it?**
- Is it recognisably *my* kind of deck — did the constraints (colours, theme, pod, budget) actually shape it?
- Did it take under 15 minutes, versus the hours it takes me manually?
- After 3 games: did it do what the summary said it would do?
- **Did the budget buy well?** Given no proxies, this is a money question: does the deck feel like good value for what it cost?

> Note: "does it contain cards I wouldn't have found myself" is *not* a success criterion, given the strongest-build default (OQ-6). Novelty is available on request, not expected by default.

> **Requirement:** keep a log of built decks with post-game notes. The tool's real accuracy can only be measured at the table, and that feedback should eventually inform the weights.

---

## 11. Questions and decisions

### 11.1 Still open

Only one remains, and it's a task rather than a decision:

| # | Question | Why it matters | Owner |
|---|---|---|---|
| **OQ-4** | Exact Moxfield / Archidekt commander-designation syntax and set-code handling | Must be verified empirically before locking the export format (FR-11). Primary docs don't cover it | Implementation spike — test against both sites |

### 11.2 Resolved

IDs kept stable so references elsewhere in this document stay valid.

| # | Question | Decision |
|---|---|---|
| **OQ-1** | Are colour dislikes hard exclusions or weighted preferences? | ✅ **Either — I declare it per constraint.** Nothing is globally hard or soft. Tool infers from phrasing, then confirms. → §FR-1 |
| **OQ-2** | Is the §4a function taxonomy right? | ✅ **Correct as specified.** Now a fixed interface; changes are additive only |
| **OQ-3** | Do you play with proxies? | ✅ **No — paper only.** Budget is a real constraint; cost efficiency is a genuine optimisation target → §FR-7 |
| **OQ-5** | Suggest commanders outside stated colours when the fit is excellent? | ✅ **Yes** — presented separately and labelled, once per build, respecting the answer → §FR-2 |
| **OQ-6** | Variety vs. strongest build? | ✅ **Tends to strongest.** Deterministic by default; I ask for spice when I want it → §FR-9 |
| **OQ-7** | Multiple pods or one? | ✅ **One pod.** No switching UX, but stored as a named record → §FR-12 |
| **OQ-8** | Teach, or just deliver? | ✅ **Explain a little, not a priority.** Terse by default, depth on request → §FR-8 |

---

## 12. Out of scope for v1

Explicitly deferred, so scope doesn't creep:

- Web UI *(deferred by design — skill first)*
- Deck upgrade mode (improve an existing deck rather than build fresh) — **strong v2 candidate**
- Multi-deck collection optimisation (sharing expensive staples across decks)
- Playtest/goldfish simulation
- Tournament metagame data (Topdeck, Videre) — only relevant at Bracket 5
- Price-drop alerts
- Sharing or publishing decks

---

## 13. Suggested build order

1. **Data layer** — MTGJSON bulk → local SQLite; Scryfall client with correct UA and rate limiting; EUR prices
2. **Validation layer** — legality checks (FR-6). Build this *early*; it's the safety net for everything else
3. **Geometry engine** — templates, curve, mana math (FR-4). Verify Karsten numbers first
4. **Scoring + selection** (FR-5) with inspectable weights
5. **Conversational layer** — brief parsing, commander selection, elicitation (FR-1/2/3)
6. **Export + explainability** (FR-8/11)
7. **Persistence** (FR-12)
8. **Refinement loop** (FR-10)
9. *Then* evaluate whether a web UI adds enough to justify building it

---

## 14. Risks

| Risk | Severity | Mitigation |
|---|---|---|
| LLM hallucinates cards that don't exist | **High** | **Every card name validated against the card DB before it reaches output.** Non-negotiable |
| Scope creep into a full deckbuilding platform | **High** | §12 is binding |
| Decks add little over an EDHREC download | Medium | Accepted tradeoff of the strongest-build default (OQ-6). Mitigated by the constraint set doing the differentiating, and by reporting overlap so it's visible rather than hidden |
| Mana base math is subtly wrong | Medium | Source Karsten's real numbers before shipping; validate against ScrollVault. **Currently `[NEEDS SOURCING]`** |
| Budget optimisation produces a functional but joyless deck | Medium | Preference weights must be able to outrank cost efficiency. Sharper risk now that proxies are ruled out |
| Scryfall changes terms or blocks the app | Medium | Correct UA + rate limiting from day one; cache aggressively |
| Export format silently breaks on import | Low | Resolve OQ-4 empirically; keep the plain names-only export as the always-works fallback |

> The hallucination risk deserves emphasis: an LLM-driven deckbuilder will invent plausible-sounding card names. The validation layer (step 2 in the build order) is what stops that reaching the output, which is why it's built before the interesting parts.
