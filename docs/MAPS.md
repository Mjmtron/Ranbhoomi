# Maps

Every mission is a hand-designed **blueprint map** (`sim/level.py: build_blueprint`). Earlier builds generated every
level from the same two-rows-of-rooms-plus-corridor template, which is why missions felt alike.

## Format
```
{ "name": "...", "outer": "STONE", "inner": "ADOBE", "void": "void_day|void_night", "light_scale": 0.9,
  "rects": { "A": [col0,row0,col1,row1], "Villa": [...] },            # room rectangles (inclusive), any id
  "rooms": { "A": {"kind": "courtyard", "codes": "rrRG", "name": "...", "wall": "PLANK", "floor": "sand",
                   "furn": [["CRATE", 20], ["BARREL", 6]] } },
  "links": [ "A-B", "A-C:open2", "B-C:open3#1" ],                      # door | open archway of width N | #k picks a position
  "stairs": [ {"room": "S", "dir": "up", "at": [c,r], "arrive": [c,r]} ],
  "lamps": [[col,row,radius,amount]], "flicker": ["tunnel"], "start": [col,row,degrees] }
```
Rules the builder enforces (clear `MapError` messages, tested): rooms are solid rectangles that do not overlap or touch
(exactly one wall tile between linked rooms), every link needs a valid position, the start is on a floor tile, and **every
enemy, item, staircase and room must be reachable from the start**. The start area is kept free of furniture.
`plan` (ASCII rows of letters) can be used instead of `rects`.

New materials: walls stone, adobe, plank, sandbag (low cover), rock, tin, pillar; floors sand, cobble, grass, planks,
snow; room kinds atrium, hangar, mess, armoury, cell, cave, tunnel, bunker, courtyard, desert, garden, quay, alley,
trench. Outdoor kinds have no ceiling and are bright in daytime maps; caves have rock ceilings, hangars tin roofs.

## The ten maps (overhead renders in `docs/maps/`)
| Mission | Map | Character |
|---|---|---|
| 1 Hostile Building | Meridian Tower | atrium ringed by offices; upper floor is a cross of corridors around a hub |
| 2 Hostage Rescue | Garden Villa | open night garden approach, L-shaped villa, gatehouse, servants' quarters |
| 3 Night Raid | Dockside Yard | huge floodlit container yard between hangars and barracks |
| 4 Underground Facility | Cave System / Server Facility | winding rock tunnels with a flanking loop, bunker, then a metal server complex |
| 5 Commander Hunt | Fortress | cobbled gate approach and courtyards, barracks wings, two-storey keep |
| Haifa 1918 | Old Town Alleys | stone lanes and houses around a main street, customs hall |
| Kohima 1944 | Terraced Hillside | timber-lined trenches radiating from a flat court, bunkers, ruined bungalow |
| Longewala 1971 | Desert Border Post | open dunes with sandbags, a walled adobe compound and a watchtower |
| Operation Cactus 1988 | Harbour Town | plaza, offices and a long planked quay under floodlights |
| Operation Raahat 2015 | Transit Terminal | gates, a large pillared departure hall, check-in and baggage halls, apron |

Historical layouts are invented, not maps of the real places; each mission's briefing says so.

## Adding a map
Copy a spec from `sim/maps.py` (built-in) or `data/campaigns/historical.json` (campaign), change rectangles/rooms/links,
then run `python -m unittest tests.test_maps tests.test_campaign`. Render an overhead view with
`python tests/render_topdown.py OUTDIR builtin|hist` (needs OpenGL; use `xvfb-run` on headless Linux).
