# Contributing

Changes reach `main` only through a branch and a pull request: branch → pull request → merge → [release by hand](#releasing). The one exception is the commit of the release workflow. Write the results of the [tests](README.md#development) into the pull request.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/): `type(scope): summary`, imperative, about 60 characters. Scopes: `server`, `cli`, `skill`, `docs`, `tests`. Add a body only if the summary is not enough.

| Type | Use for | Release |
|---|---|---|
| `feat` | New or changed behaviour, changed calculated numbers, a new pinned PoB release | Minor |
| `fix` | Fixes that change no correct number; any correction to the skill | Patch |
| `feat!`, `fix!` or a `BREAKING CHANGE` footer | Incompatible changes | Major; minor while the version is 0.x |
| `perf` | Faster, same numbers | Patch |
| `docs`, `test`, `refactor`, `chore`, `ci` | Nothing that users receive | None |

- The summary becomes the changelog entry. If numbers change, say which and how: `feat(server): count Attrition on bosses, +9% boss average`.
- Changes to the skill always use `fix(skill)` or `feat(skill)`: the plugin updates only when the version changes.
- Keep the skill agent-neutral: no client variables such as `${CLAUDE_PLUGIN_ROOT}` or `$ARGUMENTS` in `SKILL.md`; where agents differ, add a short conditional note.

## Releasing

Releases are made by hand and only from `main`. Nobody enters a version number: [python-semantic-release](https://python-semantic-release.readthedocs.io/) derives it from the commits since the last tag, by the table above.

1. Run `uv run python tests/setup_checks.py` and the other [tests](README.md#development).
2. On GitHub open **Actions → release → Run workflow** and keep the branch `main`. This needs write access to the repository. `dry_run` only shows what would happen.
3. The workflow updates the version in `pyproject.toml`, `uv.lock` and `.claude-plugin/plugin.json`, adds the commits to `CHANGELOG.md`, commits `chore(release): vX.Y.Z` to `main`, sets the tag `vX.Y.Z` and creates the GitHub release.

If no commit since the last tag calls for a release, the workflow ends without one.
