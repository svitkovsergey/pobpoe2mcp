# From the class start to the first full build

Plan backwards for the destination and forwards for playability. A shortest path to a distant notable can spend most of the opening points on attributes while another path of the same length gives damage immediately.

## Pick a route

1. Start with the skill the player actually has. Check the first act, each major skill or resource change and the hand-off to the first full build. Use ordinary points earned so far, with quest points, trials and weapon sets tracked separately. Act boundaries vary with the player.
2. Record the **order** of node IDs, including small nodes. `get_tree(ids=true).allocatedIds` is sorted by ID. It tells you membership only. Allocate one step at a time or check every prefix against the matching PoB tree. Check what `alloc_nodes` actually added, including the path and attribute choices. Even with `ok=true`, automatic pathing can overspend. Require `points.remaining >= 0` and compare `points.used` with the player's earned budget at each checkpoint.
3. Count attribute-only points and the longest run of them early. If reaching the next payoff takes a long detour, compare a nearby damage or defence branch at the same budget. Include the small nodes. Attributes can pay for gems, scaling or resources, so decide by measured results rather than a fixed travel quota.
4. Prefer a route that grows into the next stage. Revisit the later tree if a better opening still works there. When a refund pays off, show which replacement connection to finish first, which IDs to remove and when. If revising an existing guide, distinguish a fresh start from a player following the old route. Check connectivity and requirements between refunds.

## Test the opening

Use the same level, ordinary early gear, available gem ranks and sockets, enemy and earned rewards on both paths. Start without borrowed endgame attributes. Test **all** equipped supports together, reserved Spirit, weapon requirements and the largest up-front cost. Check the repeat cycle including setup and recovery. If a requirement fails, give a usable smaller link and the threshold for restoring the missing support.

Measure what the opening needs. For a spreading DoT this can be damage while active, duration, cost to infect one pack, boss refresh cost and the current defensive pool. A stronger tick can last less time or empty the mana pool. For a combo, check the order in which the generator and spender unlock. Keep the winning route and record the trade-off at any dip. Use the [search limits](calculation.md#limits).

Keep the paired inputs and results in the verification run or a small companion script. Label any isolated stat separately from the four full-build profiles. If gear, enemy or skills changed between checkpoints, compare paths **within** a checkpoint. Re-export and verify all affected builds and page selections after a revision.

## Check every tree

Required for each stage and gear set before its code is exported, and for each campaign checkpoint. [check_route.lua](../scripts/check_route.lua) runs on the loaded build. It fails if an allocated node is not connected to the class start, if ordinary points exceed what the level gives (`points.availableAtLevel` of `get_tree`; for a campaign finished early, prepend `local budget = <level − 1 + 24 + extra points>`), if a weapon set uses more points than the level gives, or if the server reports a `Passive tree` warning: nodes PoB dropped because the build relied on a link the game does not have, or a link in use drawn across an unallocated node. In the verification run (`pob-cli run`), load the build from its exported code at its stage's level. For example, when assembling the calls in Python:

```python
# skill_dir is the directory containing SKILL.md.
import json
check = (skill_dir / "scripts/check_route.lua").read_text(encoding="utf-8")
calls.append({"id": "final_95", "tool": "load_build", "args": {"pob_code": code}})
calls.append({"id": "final_95 tree", "tool": "eval_lua", "args": {"code": check}})
# one-line reasons for skills with empty sockets, as in final_95.md
reasons = {"Blood of the Arena": "the ladder leaves it empty (top support 2%)"}
sockets = 5  # fewer for a stage whose gems have fewer sockets
supports = (skill_dir / "scripts/check_supports.lua").read_text(encoding="utf-8")
lua = lambda text: json.dumps(text, ensure_ascii=False)  # a one-line JSON string is a Lua string
prefix = "local reasons = {" + ",".join(f"[{lua(k)}] = {lua(v)}" for k, v in reasons.items()) + f"}}\nlocal sockets = {sockets}\n"
calls.append({"id": "final_95 supports", "tool": "eval_lua", "args": {"code": prefix + supports}})
```

To check the order of a route too, prepend the ordered IDs:

```python
order = list(order)
if any(type(node) is not int for node in order):
    raise ValueError("Expected integer passive IDs")
prefix = "local route = {" + ",".join(map(str, order)) + "}\n"
calls.append({"tool": "eval_lua", "args": {"code": prefix + check}})
```

Only interpolate validated integer IDs. With a route, the check also fails at the first disconnected, unexpected or repeated step, or if an ordinary allocated node is missing, and reports the step count, attribute count and longest attribute run. The route excludes class starts, ascendancy, weapon set and free allocations. For special paths, alternate starts or unlock conditions, replay the steps in PoB and inspect the resulting IDs and budgets directly.
