# godot-skills

Agent skills for building Godot 4 games the way a Godot developer would: scene-first, with the engine's native primitives. Engine-specific on purpose. Generic workflow skills stay generic; a Godot project's `AGENTS.md` points here.

## Skills

- **`godot`**: which node, resource and pattern to use for each job, the Godot structure section that tickets carry, and `scripts/smell_check.py`, which flags code that bypasses those primitives.

## Install

```sh
npx skills add LightForgeLabsStudio/godot-skills -g
```

This installs the skill for Claude Code and Codex alongside your other skills.

## Wire a project to it

Add this to the project's `AGENTS.md`:

```markdown
- **Godot work** follows the `godot` skill: tickets carry its Godot structure section,
  and validation runs its smell check.
```

Then run the smell check from the project's validation script, over the game-code folders, and fail validation when it exits non-zero:

```powershell
& python "$HOME\.agents\skills\godot\scripts\smell_check.py" game foundation
if ($LASTEXITCODE -ne 0) { throw "smell check failed" }
```

It reads `.gd` and `.tscn` files. Point it at the installed skill rather than copying the script into the project, so every project runs the current rules. CI installs the skill with `npx skills add LightForgeLabsStudio/godot-skills -g -y`.

`--report` prints findings without failing, which is useful for sizing a retrofit on an existing codebase.

### Adopting it on an existing codebase

Run from the project root so paths match between runs:

```powershell
# Skip tooling you've decided is exempt, by file or folder name (globs).
$exclude = @("--exclude", "debug", "--exclude", "*Debug*", "--exclude", "*Sandbox*")
# Record today's findings once, and commit the file.
& python $smell scripts @exclude --write-baseline tools/godot_smell_baseline.txt
# In validation: fail only on findings the baseline doesn't record.
& python $smell scripts @exclude --baseline tools/godot_smell_baseline.txt
```

Baseline entries hold the path, rule and source line, not the line number, so unrelated edits don't stale them. Fixing a finding makes its entry unused; the check says so, and you delete the line. The baseline only ever shrinks. Tag a deliberate exception `# godot-ok: <reason>` (`; godot-ok: <reason>` in a `.tscn`) on or above the line.

## Develop

```sh
python -m unittest discover tests
```
