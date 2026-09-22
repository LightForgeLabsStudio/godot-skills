# UI

## Theme

One project `Theme` resource holds fonts, font sizes, colours and `StyleBox`es. Set it on the UI root; every `Control` below inherits it. A distinct shared look (a card face, a queue row, a primary button) is a **theme type variation**; a one-off state may use a node override. A script that sets a colour or builds a `StyleBox` is holding theme data in the wrong place.

Fonts are font files committed to the project and assigned in the theme. The engine's fallback font is a placeholder.

## Layout

Anchors place a control relative to its parent's rectangle; containers place their children from the space they have. Static layout — bars, docks, panels, lists — is containers and anchors authored in a `.tscn`, so it holds at every window size under the project's stretch settings. A layout whose children animate is a custom `Control` — see [motion.md](motion.md).

Size text and targets for the base resolution in `project.godot`, then check the layout at the largest window size the game supports.

## Components

Each repeated UI element (card, queue row, meter) is its own `.tscn` with a script exposing one typed state setter. The parent instances it once and calls the setter when state changes; the component updates its own `Label`s and properties. `_draw()` inside a component is for its non-text shapes only — a meter's arc, a drop outline.

## Input routing between UI and world

- `mouse_filter`: `STOP` on controls that take clicks, `PASS` on containers whose children do, `IGNORE` on decoration and overlays. A full-screen overlay left on `STOP` eats every click meant for the world.
- The UI gets input first (`_gui_input`); the world hears what the UI leaves unhandled (`_unhandled_input`, `Area2D.input_event`).
- World picking on `Area2D` needs `physics_object_picking = true` on the viewport that renders the world. It is off by default, and a `SubViewport` host (menu shells, split screens) has its own setting.
- Test input through every path the game launches by — direct scene run and through the menu shell — since a `SubViewport` host changes coordinates and picking.
