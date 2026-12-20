"""Check the skill's support validator on the example build and on a small build.

    uv run python tests/support_checks.py
"""
import json
from pathlib import Path

from pob_mcp import PobError
from pob_mcp.tools import PobTools

ROOT = Path(__file__).parents[1] / "skills/poe2-build"
CHECK = (ROOT / "scripts/check_supports.lua").read_text(encoding="utf-8")
EXAMPLE = (ROOT / "assets/cyclone-final_95.pob.txt").read_text(encoding="utf-8").strip()
REASONS = {"Blood of the Arena": "the ladder leaves it empty", "Attrition": "the ladder leaves it empty",
           "War Banner": "no other support on a tenth of the ladder"}


def main():
    t = PobTools()

    def check(reasons=None, sockets=None):
        prefix = ""
        if reasons is not None:
            lua = lambda text: json.dumps(text, ensure_ascii=False)  # as in references/progression.md
            prefix += "local reasons = {" + ",".join(f"[{lua(k)}] = {lua(v)}" for k, v in reasons.items()) + "}\n"
        if sockets is not None:
            prefix += f"local sockets = {sockets}\n"
        return t.eval_lua(prefix + CHECK)["value"]

    def reject(message, **kwargs):
        try:
            check(**kwargs)
        except PobError as exc:
            assert message in str(exc), exc
            return str(exc)
        raise AssertionError(f"Accepted: {kwargs}; expected {message}")

    try:
        # The example: every skill is supported or has a reason; default attacks are skipped.
        t.load_build(pob_code=EXAMPLE)
        result = check(REASONS)
        found = {s["skill"]: s for s in result["skills"]}
        assert result["sockets"] == 5, result
        assert found["Cyclone"]["supports"] == 5 and "reason" not in found["Cyclone"], found
        assert found["Blood of the Arena"] == {"skill": "Blood of the Arena", "supports": 0, "reason": REASONS["Blood of the Arena"]}, found
        assert not {"Sword Slash", "Mace Strike", "Parry", "Raise Shield"} & set(found), found
        error = reject("Supports missing without a reason")
        for part in ("Blood of the Arena 0/5", "Attrition 0/5", "War Banner 2/5"):
            assert part in error, error
        assert "Cyclone" not in error and "Shield Charge" not in error, error
        reject("Attrition 0/5", reasons={**REASONS, "Attrition": " "})
        error = reject("Attrition 0/2", sockets=2)
        assert "Attrition 0/2" in error and "War Banner" not in error, error

        # A disabled group is not checked; an enabled one is.
        t.new_build("Duelist", level=90)
        cyclone = {"skill": "Cyclone", "supports": ["Burgeon II", "Close Combat II", "Momentum", "Heavy Swing", "Heft"]}
        t.set_skills([cyclone, {"skill": "Herald of Blood", "enabled": False}])
        assert [s["skill"] for s in check()["skills"]] == ["Cyclone"]
        t.set_skills([cyclone, {"skill": "Herald of Blood", "supports": ["Maim"]}])
        reject("Herald of Blood 1/5")
        # Every active gem of a group is checked; a reason with quotes passes.
        t.set_skills([cyclone, {"gems": ["Herald of Blood", "War Banner", "Maim"]}])
        error = reject("Herald of Blood 1/5")
        assert "War Banner 1/5" in error, error
        assert check({"Herald of Blood": 'one "support"', "War Banner": "x"})["skills"][1]["reason"] == 'one "support"'
    finally:
        t.engine.close()
    print("Support checks passed")


if __name__ == "__main__":
    main()
