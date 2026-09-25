# Audio

Sound is a node, like everything visible. The node that owns an event owns the player that sounds it, authored in its `.tscn` with `stream`, `bus` and `max_polyphony` set in the inspector. Check the project's pinned Godot version's docs: Godot 3 names (`pause_mode`, `Listener2D`, `AudioStreamRandomPitch`) are wrong in 4.

## Which player

- **`AudioStreamPlayer`**: non-positional. UI, cards, menus, music, stings.
- **`AudioStreamPlayer2D`**: positional, attenuated and panned by distance to the listener. A child of the world object that makes the sound, so it moves with it.
- **`AudioStreamPlayer2D.play()` starts on the next physics frame**; `AudioStreamPlayer.play()` starts now.
- A sound that belongs to a motion beat plays from that motion: `tween.tween_callback(player.play)` at the point it lands, or an audio track in the `AnimationPlayer`. Sound and motion then start, pause and stop together. A sound played from the model signal instead runs ahead of a queued animation.
- Signals start sounds. Polling state each frame to find the moment is the same red flag as for motion.

## Streams

- **Variation**: an `AudioStreamRandomizer` `.tres` as the `stream`. It picks from a pool (no immediate repeats by default) and applies `random_pitch` / `random_pitch_semitones` and `random_volume_offset_db`. One clip with pitch variation already stops a repeated sound sounding mechanical. Vary sounds that repeat quickly; keep a sound fixed where the player must learn it as a cue.
- **Overlap**: `max_polyphony` (default 1) is how many sounds one player plays at once; past it, the oldest is cut. Raise it for rapid one-shots from one source instead of pooling players.
- **Looping is an import setting**: WAV *Loop Mode* (Forward and others, with loop points), Ogg and MP3 *Loop* with *Loop Offset*. A looping asset never emits `finished`; code starts and stops the player.
- **WAV for short, repeated effects; Ogg for music and long sounds.** WAV decodes almost free; Ogg is smaller and costs CPU. WAV import compresses with Quite OK Audio by default. *Trim* removes the silence that delays a one-shot.
- **Synthesized sound**: bake a fixed cue to a WAV asset (build an `AudioStreamWAV` and call `save_to_wav()`, or export from any synth tool) and play it like any clip. `AudioStreamGenerator` is for sound driven continuously by live state; the class reference advises C# or GDExtension, or a low mix rate (11025 or 22050 Hz) from GDScript.
- **Music**: `AudioStreamPlaylist` (ordered or shuffled, with fades), `AudioStreamInteractive` (clips and beat-timed transitions, switched with `get_stream_playback().switch_to_clip_by_name()`), and `AudioStreamSynchronized` (stems in sync). All are streams on an ordinary player.

## Buses

Players pick a bus by name, from `default_bus_layout.tres`. An unknown name, or a renamed bus, falls back to Master without an error, so keep bus names fixed. Group by what the player's volume sliders should control (Music, SFX, UI). Put effects on buses, not baked into files. Buses are the volume controls: a script scaling each player's `volume_db` from settings is doing a bus's job.

## Positional sound

- **The listener is the screen centre** unless an `AudioListener2D` is made current. With a `Camera2D`, the camera is the de facto listener. `Camera2D` has no listener property, and none is needed.
- **Attenuation** is `(1 − distance / max_distance) ^ attenuation` in world units; beyond `max_distance` (default 2000) the player is silent. On a small board the default hears everything at nearly full volume, so set `max_distance` per player where distance should read. A sound that should swell from silence starts beyond it.
- **Pan** follows screen x, scaled by `panning_strength` and the project's `audio/general/2d_panning_strength` (default 0.5, tuned for headphones).
- **A `SubViewport` hears 2D audio only with `audio_listener_enable_2d = true`**; it defaults to false. Menu shells that render the game in a `SubViewport` need it set. The root window has it on.

## Pause

- **A node that can't process pauses its own streams** and resumes them from the same point when it can again. This follows `process_mode`, so tree pause (`SceneTree.paused`) freezes every Pausable player with no code.
- **Freeze one branch without pausing the tree** by setting its root's `process_mode` to `PROCESS_MODE_DISABLED` and back to Inherit. Descendants get the same pause notification, so their streams, bound tweens, animations and particles stop. So does their `Area2D` picking: keep hover targets that must work while frozen outside that branch.
- A simulation paused by a zero delta pauses nothing engine-timed: sound, tweens, `AnimationPlayer`, `AnimatedSprite2D` and particles keep running until something above freezes them.
- **Menu and music players that must sound under a pause menu** run at `PROCESS_MODE_ALWAYS`. A paused `AudioStreamPlayer` still starts a new sound on `play()`; a paused `AudioStreamPlayer2D` holds it until it can process.
- `Engine.time_scale` and delta multipliers don't change audio speed. `pitch_scale` changes pitch and tempo together.

## Checking sound

Listen in a real run through every launch path; a `SubViewport` host changes what is heard. `--write-movie out.png` writes a WAV next to the frames, so a motion clip captures its sound for review. `--headless` runs with the Dummy audio driver, so headless validation is silent: it can assert that a player's `playing` became true, but only a listen judges the sound.
