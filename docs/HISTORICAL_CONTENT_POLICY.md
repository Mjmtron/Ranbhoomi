# Historical content policy

Rules the campaign data must follow (enforced by `sim/campaign.py` validation and `tests/test_campaign.py`):

1. Every story paragraph carries a status:
   * **verified** - backed by at least one source listed on the mission (title + URL).
   * **fictionalised** - invented for gameplay. This is always true for the playable scenario, the player character,
     squad members and all radio dialogue.
   * **disputed** - accounts or figures differ between sources. A `note` is mandatory and says which sources disagree.
2. The playable protagonist must be a named fictional character. No invented dialogue is attributed to real people.
3. Real people appear only in verified history text, using facts from the listed sources.
4. Figures (strengths, losses, totals, durations) are written as ranges and marked disputed when sources differ.
5. The scenario text must state plainly when the real event cannot be represented by the game (for example
   Longewala was an armoured/air defensive battle; the mission is an invented infantry scenario in the same sector).
6. Weapons, uniforms and equipment shown in a mission are stand-ins until the Phase 3 weapon catalogue and Phase 4
   character models exist; the briefing says so (`weapon_note`).
7. Recent or politically sensitive events (for example 2016-2025 operations, Galwan, Balakot, Doklam, Operation
   Sindoor) need a larger source set (official statements from each side, independent journalism and academic work)
   and will be written with the same labels; they are intentionally not in the sample campaign.
8. Do not glorify civilian casualties. Humanitarian and evacuation missions are optional and non-combat.

## How the sample campaign was checked
The facts in `data/campaigns/historical.json` were checked against the listed sources during development (web search,
December 2026). Several are secondary sources (encyclopedias, news outlets); before publishing a release, have the
text reviewed against primary or scholarly works and replace weak sources.
