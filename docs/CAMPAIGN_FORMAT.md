# Campaign file format (`data/campaigns/<name>.json`)

```
{ "id": "historical", "title": "...",
  "eras": [ {"id": "ww1", "title": "WORLD WAR I", "years": "1914-1918"} ],
  "missions": [ MISSION, ... ] }
```
Missions are listed in play order. `unlock_after` names a mission id that must be completed first; `optional: true`
missions never block progression; `non_combat: true` is informational.

MISSION fields
| field | meaning |
|---|---|
| id, era, title, location, date | identification (era must exist) |
| protagonist | `{name, status: "fictionalised"}` (required) |
| history | list of `{text, status, note?}` - the historical record shown on the briefing |
| scenario | list of fictionalised `{text, status}` - what the player actually does |
| radio | `[[seconds, "line"], ...]` in-game radio lines, always fictional |
| debrief | `{success: [...], fail: [...]}` status items |
| sources | `[{title, url}]` - required when anything is verified or disputed |
| weapon_note | shown on the briefing (stand-in weapons etc.) |
| cfg | `loadout` (weapon ids M4 AK MP5 SHOTGUN PISTOL SNIPER), `equip` {flash, smoke, frag, breach counts}, `theme` ("period" = plaster/timber ceilings, "modern"), `void` (void_day/void_night), `light_scale`, `reinforce`, `enemy_style` {uni, pants, helmet, hat}, `hostage_label`/`hostage_verb` (for example "evacuee"/"Help") |
| level | `{floors: [...], objectives: [...]}` using the same room tuples as `sim/missions.py` (`[width, "kind", "codes"]`) |

Spawn codes: R/r rifleman (guard/patrol), G guard, H heavy, S sniper, C commander, c civilian, h hostage/evacuee,
m medkit, a ammo, v armour vest, i intel, t terminal.
Objective kinds: kill_all, intel, clear_rooms, par_time, rescue, no_hostage_loss, no_civ_loss, no_alarm,
kill_commander, hack.

Run `python -m unittest tests.test_campaign` after editing; it reports every rule that is broken.
