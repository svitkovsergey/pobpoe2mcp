# Rotation profiles

PoB calculates each stat set of a skill (a slam, its aftershock, a wave) with the full build. It does not know how often the secondary parts occur, how many of them hit the target, how long an empowered window lasts or what the setup costs. `rotation_dps` adds exactly this, from data. No code is needed.

Write a profile for every skill. A skill that PoB adds up needs one part, `{"name": "hit", "stat_set": 1, "output": "TotalDPS"}`, and `"window_s"`: the seconds it is used without a break, over which `opening_s` averages Burgeon and Momentum.

The server's [docs/rotation.md](https://github.com/svitkovsergey/pobpoe2mcp/blob/main/docs/rotation.md) defines every field, the arguments and the result. Read it before writing a profile; if the server is a tagged release, read `https://raw.githubusercontent.com/svitkovsergey/pobpoe2mcp/v<serverVersion>/docs/rotation.md` instead. This file covers how to fill a profile in and how to check it.

For Cyclone use the built-in profile `cyclone`. Its scenarios assume a Duelist with War Banner; [docs/rotation.md](https://github.com/svitkovsergey/pobpoe2mcp/blob/main/docs/rotation.md#scenarios) lists them. If your build differs, override the values or pass your own profile.

## Where the numbers come from

1. `search_gems` gives the `skillId`.
2. `search_gems("<gem>", detail=true)` lists the stat sets and their constant stats in `statSets`.
3. Frequencies, durations and counts appear under `constantStats`, for example as `…_frequency_ms`. Refer to them by name, so that they follow PoB's data.
4. If PoB lacks a value, copy it from the gem text on poe2db as a literal.
5. What neither has is an assumption. Give it a conservative value and a sensitivity row in the report.

## Writing a profile

Pass the profile as an object in the argument `profile`; users cannot add files to the installed server. Keep it as `profile.json` in the build folder, and note the source of every literal in the report.

```json
{
  "name": "my-skill",
  "skill_id": "<skillId>",
  "window_s": {"stat": "<duration stat>", "scale": 0.001},
  "setup": {"skills": ["<setup skill>"], "fallback_s": 1.0},
  "parts": [
    {"name": "hit", "stat_set": 1, "output": "TotalDPS", "outside_window": true},
    {"name": "wave", "stat_set": 2, "output": "AverageDamage",
     "interval_s": {"stat": "<frequency stat>", "scale": 0.001},
     "rate_scales_with_speed": true, "hits": 1}
  ],
  "scenarios": {
    "boss_opening": {"opening_s": 20, "config": {"<buff option>": "<average>"}, "parts": {"wave": {"hits": 1}}},
    "boss": {"opening_s": 20, "config": {"<buff option>": "<maximum>"}, "parts": {"wave": {"hits": 1}}},
    "clear": {"opening_s": 20, "config": {"<buff option>": "<maximum>"}, "parts": {"wave": {"hits": 2}}},
    "pessimistic_boss": {"opening_s": 20, "config": {"<buff option>": "<off>"}, "parts": {"wave": {"hits": 1}}}
  }
}
```

- The four scenarios are the four profiles from [calculation.md](calculation.md#profiles). Put every other option that differs between them into each `config`.
- In `boss_opening` leave Rage, Presence, Burgeon and Momentum out of `config`: `opening_s` calculates them, and a value in `config` replaces the calculated one. In the other scenarios set Rage and Presence in `config`; `opening_s` then averages only the ramp-ups of the window.
- Leave the enemy type and level out of the scenarios and set them in the build with `set_config`: they change with the stage, and a scenario overrides the build.
- If one part keeps an ailment on the enemy all cycle, switch on that enemy condition (such as `conditionEnemyBleeding`) in the non-pessimistic scenarios, so that the other parts get their bonuses against it.
- Use `TotalDPS` for what happens on every use, and `AverageDamage` with an interval for everything else.
- A combo (stat sets in a fixed order, such as two strikes and a final strike) has one `TotalDPS` part per stat set with `"interval_s": 1` and `"hits"` = its share of the combo time, (n ÷ m) ÷ Σ(n ÷ m). Here n is the uses per combo, from the gem text and the stat set labels, and m is 1 + `supplementary_stat_container_attack_speed_+%_final` ÷ 100 of the stat set. Ice Strike: 2 ÷ 1 and 1 ÷ 0.5 give 0.5 and 0.5:
  ```json
  {"skill_id": "IceStrikePlayer", "window_s": 1, "parts": [
    {"name": "normal", "stat_set": 1, "output": "TotalDPS", "interval_s": 1, "hits": 0.5},
    {"name": "third", "stat_set": 2, "output": "TotalDPS", "interval_s": 1, "hits": 0.5}]}
  ```
- Each setup skill must be the first gem of an enabled group. If the answer has no `rotation.setup`, a setup skill was not found and `fallback_s` was used.
- The measured setup is one use of each setup skill. List what else every cycle needs, such as the end of a channel and placing a banner, under `overhead` of the scenario.
- If you pass `setup_s`, pass `setup_dps` too, otherwise the setup deals no damage. It is an average over the whole `setup_s`: measured `setupDps` × measured `setupS` ÷ new `setup_s`.
- Arguments of the call override the profile and the scenario; only the `extra_more` lists add up. Therefore never pass `surface` together with a pessimistic scenario.
- Give a buff that is on part of the time as `"uptime": {"<option>": 0.75}` in the scenario: both states are measured on the build at hand.
- Each entry of `extra_more` is a manual estimate and must appear in the report. A scenario that has one belongs to the build it was made for.

## Check the profile

- Recalculate one part by hand from `perHit`, `perSecond` and `hitsPerTarget`.
- Compare `perSecond` with the gem text.
- Compare a part that uses `TotalDPS` with `get_stats` under the same config. `get_stats` shows the stat set that is selected in the build. For another one, save the build and run this script with `pob-cli run check.json --build <build.xml>` ([command](../SKILL.md#2-check-the-engine)); the saved build stays as it is:
  ```json
  [{"tool": "eval_lua", "args": {"recalc": true, "code": "local g = build.skillsTab.socketGroupList[build.mainSocketGroup].gemList[1]; g.statSet = g.statSet or {}; g.statSet[g.gemData.grantedEffect.id] = 2; return 1"}},
   {"tool": "get_stats", "args": {"keys": ["TotalDPS", "AverageDamage", "Speed"]}}]
  ```
- Vary every assumption (hits, setup, uptime) and note the effect on the average.
- Look for double counting: damage that PoB already includes in another stat set, or a rate that is already in `TotalDPS`.
- If overlapping ailments matter, check whose rate PoB uses, and correct it with `applications`.

## If it cannot be modelled

Some mechanics do not fit: chains that depend on the enemy's position, resources that PoB does not spend, triggers without a known rate. Say "PoB does not calculate this", leave it out of the headline, and give an estimated range with the formula. A guess must not look like a measurement.
