# The Godot structure section

Every ticket that adds or changes something visible in a Godot project carries this section. The ticket writer fills it in; the implementer builds this tree rather than inventing one. Done when every element of the spec or mock appears in the tree and every transition appears under Motion.

Copy the block below into the ticket and replace the example.

```markdown
## Godot structure

### Scene tree
    PlayHud (Control, play_hud.tscn, play_hud.gd)
    ├── TopBar (PanelContainer)
    │   └── Money (Label)
    ├── Dock (MarginContainer)
    │   ├── WaterDrop (water_drop.tscn)
    │   └── Hand (HandLayout, hand_layout.gd)   ← custom Control, not a BoxContainer
    │       └── CardView ×n (card_view.tscn)     ← one per card, persists while in hand
    └── DragLayer (Control)                      ← held card is reparented here

### Primitives
- Hand: custom `Control` computing a target transform per card; cards ease toward it in `_process`. Containers can't animate their children.
- Field hover: `Area2D` per field with `input_pickable`; `SubViewport.physics_object_picking = true` on the host viewport.

### Signals and calls
- `CardCycle.card_drawn(card)` → `PlayHud` adds one `CardView`, starting at the draw pile.
- `CardView.drag_started(card)` → `PlayHud` reparents the view into `DragLayer`.
- `PlayHud.card_play_requested(card, field)` → `Farm` calls `Run.play_card`, then `PlayHud.confirm_card_play(card, ok)`.

### Data
- Card definitions: `CardData` `.tres` resources. Sizes, colours and fonts: `hud_theme.tres`.

### Motion
| Transition | Trigger | Primitive | Duration |
|---|---|---|---|
| Card draws in | `card_drawn` | target-easing from pile position | ~0.25s |
| Hover lift, neighbours part | `mouse_entered` | target-easing | ~0.1s |
| Cancel, card returns | release off target / right-click | target-easing back to slot | ~0.2s |
| Money bumps | `money_changed` | `Tween` on scale | 0.35s |

Durations and levels are starting values for tuning: tests read them from the scene, never pin them.

### Acceptance clips
- Draw, hover, drag to a field, cancel back to the hand, play. One `--write-movie` clip each.
```

Name the scene file and script for every node that has one. Mark every node that persists across state changes, and every node that is created or freed, with when.
