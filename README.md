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

Then run the smell check from the project's validation script, over the game-code folders:

```sh
python ~/.agents/skills/godot/scripts/smell_check.py game foundation
```

`--report` prints findings without failing, which is useful for sizing a retrofit on an existing codebase. Tag a deliberate exception `# godot-ok: <reason>` on or above the line.

## Develop

```sh
python -m unittest discover tests
```
