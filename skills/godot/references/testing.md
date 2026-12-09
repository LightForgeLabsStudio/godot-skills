# Testing

A test drives time with the tool that owns the thing it checks, and asserts behaviour, not the numbers someone will tune tomorrow. Facts here are checked against GUT 9.6 and the Godot 4.6 class reference; check the project's pinned versions.

## Which driver advances what

| Under test | Driver | Note |
|---|---|---|
| A node's own `_process` / `_physics_process` | `simulate(node, n, dt, true)` | Calls the script's methods on the node and its descendants. Pass `true`: the default `check_is_processing = false` calls them even after `set_process(false)`, so a node that never wakes up still passes. |
| A `Tween` | `tween.pause()`, then `tween.custom_step(dt)` | Find it with `get_tree().get_processed_tweens()`. A tween bound to a node outside the tree doesn't step. |
| An `AnimationPlayer` | `callback_mode_process = ANIMATION_CALLBACK_MODE_PROCESS_MANUAL`, then `advance(dt)` | Without manual mode it also advances on every real frame the test awaits. |
| Physics bodies, `Area2D` overlaps | `await wait_physics_frames(n)` | Overlap lists update during the physics step, not when a node moves. `wait_until` on the overlap is sturdier than a frame count. |
| `Timer`, `create_timer`, `call_deferred`, `await` chains | Real frames: `await wait_process_frames(n)`, `wait_seconds(t)`, `wait_until(cond, max_t)` | Nothing steps a `Timer` by hand. |

`simulate()` is a plain method call. It never touches `Timer`s, `Tween`s, `AnimationPlayer`, particles, the physics server, `SceneTree.paused` or `process_mode`. With `true` it reads `is_processing()` / `is_physics_processing()`, the `set_process` flags, not `can_process()`, so a node that pause or `PROCESS_MODE_DISABLED` would stop still runs under `simulate()`. A node in the tree that is processing also advances on every frame the test awaits, on top of what `simulate()` gives it.

## Pause

`simulate()` can't show pause. Use the real tree:

```gdscript
const MeterScene := preload("res://ui/meter.tscn")


func after_each() -> void:
	get_tree().paused = false
	Engine.time_scale = 1.0


func test_paused_meter_holds() -> void:
	var meter: Meter = add_child_autofree(MeterScene.instantiate())
	var before := meter.value
	get_tree().paused = true
	await get_tree().create_timer(0.3, true).timeout
	assert_eq(meter.value, before)
```

- `create_timer(t, true)` keeps counting while paused (`process_always` defaults to `true`; say it anyway).
- GUT's `wait_seconds`, `wait_until`, `wait_while` and the timeout of `wait_for_signal` count time in a pausable node, so they stall while the tree is paused. `wait_process_frames` / `wait_physics_frames` count `SceneTree` frame signals, which fire while paused.
- Pausing also stops the physics server.
- Restore `paused` and `Engine.time_scale` in `after_each()`, not at the end of the test: a failed assert or an error leaves them set for every test that follows.

## Sound and look, headless

`--headless` runs the Dummy audio driver and no renderer. Assert what the node holds: `playing`, `stream`, `bus`, the stream's loop setting, `visible`, `z_index`, `modulate`. An `AudioStreamPlayer2D` starts on the next physics frame ([audio.md](audio.md)), so await one before asserting `playing`. Whether it sounds or looks right is judged by a listen or a captured frame, never by a headless test.

## Don't pin tuned values

Durations, dB levels, pitches, colours and offsets are starting values a designer tunes. A test that repeats them fails on every tuning pass and catches nothing. Assert instead:

- **An offset over the authored value.** Read the value from the scene before driving, then assert the change: `assert_almost_eq(player.volume_db, authored_db - DUCK_DB, 0.01)` where `DUCK_DB` is the code's own constant. If `_ready()` rewrites the property, read the `.tscn` value from `PackedScene.get_state()`: walk `SceneState.get_node_count()` / `get_node_path(i)`, then `get_node_property_name(i, p)` / `get_node_property_value(i, p)`. Properties left at their default aren't stored.
- **The value the arguments imply.** `assert_almost_eq(player.pitch_scale, pow(2.0, semitones / 12.0), 0.0001)`. Divide by `12.0`: `int / int` truncates.
- **A relation.** Quieter than, above, brighter than, later than: `assert_lt(hit.volume_db, authored_db)`.
- **Presence.** The player exists, is on the named bus, and started.
- **Animation timing from the `Animation`.** `anim.length`, `anim.track_get_key_time(anim.find_track(path, type), k)`. A `Tween` exposes elapsed time, not length, so read its duration from the exported var or constant the script passes in.
- **Nodes counted by role.** A group, a class, a `%Name`. Not `get_child_count()`: scenes gain helper children (a `Timer`, a player) and the count changes with no change in behaviour.

Floats compare with `assert_almost_eq`. In GUT's deep compares an `int` never equals a `float` (`2 != 2.0`).

## GUT gotchas

- **Parameterized tests**: `ParameterFactory.named_parameters(['name', 'semitones'], [['up', 12], ['down', -12]])`, consumed by `func test_x(p = use_parameters(params))` as `p.semitones`.
- **Inner test classes** must start with `Test` (the `inner_class_prefix`), extend `GutTest`, and take no constructor parameters. Each runs as its own script: its own `before_all` / `before_each` / `after_each`, never the outer script's. They run after the outer script's tests.
- **Doubles** leave native methods out by default (`DOUBLE_STRATEGY.SCRIPT_ONLY`): `_ready` is doubled, `set_position` isn't. `INCLUDE_NATIVE` adds them, but statically typed callers bypass the override. Static methods are never doubled, so they can't be stubbed or spied. Doubling an inner class needs `register_inner_classes(OuterScript)` first, once, in `before_all`.
- **Errors fail tests.** Since GUT 9.5, an unexpected `push_error` or engine error fails the test that raised it (`failure_error_types` in `.gutconfig.json` defaults to engine, push_error and GUT errors). Claim an expected one with `assert_push_error("text")` / `assert_engine_error("text")`, or a count with the `_count` variants; each error can be claimed once. `push_warning` doesn't fail a test.
