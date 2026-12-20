"""Check the skill's route validator against real PoB allocations (tree 1_0).

    uv run python tests/progression_checks.py
"""
from pathlib import Path

from pob_mcp import PobError
from pob_mcp.tools import PobTools

CHECK = (Path(__file__).parents[1] / "skills/poe2-build/scripts/check_route.lua").read_text(encoding="utf-8")


def main():
    t = PobTools()

    def check(ids):
        prefix = "local route = {" + ",".join(map(str, ids)) + "}\n" if ids else ""
        return t.eval_lua(prefix + CHECK)["value"]

    def reject(ids, message):
        try:
            check(ids)
        except PobError as exc:
            assert message in str(exc), exc
        else:
            raise AssertionError(f"Accepted invalid route: {ids}")

    try:
        # Asking for the notable too soon lets PoB add an unintended path.
        t.new_build("Witch", level=6)
        premature = [4739, 51184, 18845, 1755, 41965]
        result = t.alloc_nodes(premature)
        assert result["ok"] and result["points"]["remaining"] < 0
        reject(premature, "Step 2")

        # Two legal paths to Raw Destruction at the same ordinary point budget.
        for path, attributes in [([4739, 22419, 18407, 47555, 51184], 3),
                                 ([4739, 18845, 1755, 41965, 51184], 0)]:
            t.new_build("Witch", ascendancy="Lich", level=6)
            t.alloc_nodes([*path, 33570], attribute="Intelligence")
            before = t.get_tree(ids=True)
            assert before["points"]["remaining"] == 0
            assert before["ascendancyNodes"]
            result = check(path)
            assert result["steps"] == 5 and result["attributes"] == result["longestAttributeRun"] == attributes, result
            assert (result["points"], result["pointsAtLevel"]) == (5, 5), result
            reject(sorted(path), "no earlier neighbor")
            reject(path[:-1], "omits allocated node")
            reject(path + [path[-1]], "repeated node")
            reject(path + [33570], "unexpected")
            assert "steps" not in check([])
            t.set_character(level=5)
            reject(path, "5 ordinary points used, 4 available at level 5")
            t.set_character(level=6)
            assert before == t.get_tree(ids=True)
    finally:
        t.engine.close()
    print("Progression checks passed")


if __name__ == "__main__":
    main()
