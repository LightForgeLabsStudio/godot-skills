# Motion

Motion is what separates a game that feels built from one that feels assembled. Every transition the player can see — draw, hover, pick up, cancel, play, reward — has an owner node and a primitive.

## Choosing the primitive

- **Target-easing** for anything the player can interrupt: hand layouts, hover lifts, drag followers, snap-back. Each frame the node moves a fraction of the way to a target the layout sets. Interrupting mid-motion just changes the target, so nothing ever jumps.
- **`Tween`** for fire-and-forget one-shots: a pop on a money label, a shake on a blocked pile, a card flying to a queue slot. Create a fresh tween per play with `create_tween()` on the moving node; keep a reference and `kill()` it before starting another on the same property. Tweens can't be reused, and two tweens on one property fight.
- **`AnimationPlayer`** for authored, multi-track sequences a designer tunes in the editor: a harvest burst that scales, fades and plays a sound together.

Signals start motion. The node that animates connects to the event (`card_drawn`, `job_finished`, `money_changed`) and owns its own tween or target. The model never passes animation timers down.

## Target-easing

Frame-rate independent exponential smoothing, in `_process`:

```gdscript
const SHARPNESS := 18.0  # higher = snappier

var target_position: Vector2
var target_rotation := 0.0
var target_scale := Vector2.ONE


func _process(delta: float) -> void:
	var t := 1.0 - exp(-SHARPNESS * delta)
	position = position.lerp(target_position, t)
	rotation = lerp_angle(rotation, target_rotation, t)
	scale = scale.lerp(target_scale, t)
```

Set `pivot_offset` to the control's centre (or bottom centre for a card that lifts) so scale and rotation happen around the right point.

## Animated layouts (card hands and the like)

Containers place their children and ignore manual positioning, so a layout whose children move is a custom `Control`, not a `BoxContainer`:

1. The layout keeps one child view per item, keyed by the item (`Dictionary[CardData, CardView]`). An added item gets a new view starting where it comes from (the draw pile); a removed item's view is taken out or animated away. Surviving views are never recreated.
2. On any change — item added or removed, hover, drag start or end, resize — the layout recomputes each view's target position, rotation, scale and `z_index`. A fan is a slice of an arc; overlap tightens as the count grows; the hovered card lifts and straightens, and its neighbours part.
3. Each view eases toward its target (above). The layout never sets `position` directly.

Items enter and leave on the model's signals (`add_card` on `card_drawn`, `remove_card` on a play), and the layout recomputes targets only when something changes: an item added or removed, hover, a drag starting or ending, a resize. Views ease every frame; targets don't.

### Hover in animated layouts

The **layout** decides which child is hovered, not the child. A child that decides for itself lifts off the pointer, loses hover, drops back under it and regains it: it jitters. So:

- Each child's `mouse_filter` is `IGNORE` for hover. The layout reads the pointer and tests it against each item's **resting** slot, which doesn't move when the item lifts.
- A slot's hover zone runs from the bottom of the screen up to the top of the lifted item, so moving up onto a lifted card keeps it hovered.
- Hover is **sticky**: the hovered item keeps it until the pointer is inside another slot's zone by a margin, or leaves the layout's zone.
- The lift is applied in one place, from one tunable value.
- Input order follows the scene tree, not `z_index`. Raising a child's `z_index` draws it on top, but an overlapping sibling later in the tree still gets the pointer, which is one more reason the layout owns hover.

The hover function is pure maths over slot rectangles and the pointer, so test it with GUT: bottom edge to lifted top keeps the same item, and a slot boundary doesn't alternate.

A dragged view leaves the layout (reparent to a drag layer above everything, `reparent(node, true)` keeps its global transform), and the layout closes the gap by recomputing targets for the remaining views. On cancel, the view reparents back and its target is its slot again, so it glides home while the hand reopens the gap.

## Drag

For dropping onto other `Control`s, Godot's built-in drag and drop fits: `_get_drag_data()`, `set_drag_preview()`, `_can_drop_data()`, `_drop_data()`. For dropping onto the world, run a manual drag: past a small threshold the view follows the pointer by target-easing, the world target under the pointer highlights through its `Area2D` hover, and release resolves against the hovered target. Right-click and `ui_cancel` cancel.

## Checking motion

A still frame can't show motion. Capture a clip with `--write-movie out.png --fixed-fps 30 --quit-after N` and look through the frames of each transition: no frame where anything teleports, and every interrupted motion continues smoothly from where it was.

A clip driven by scripted input (`Input.parse_input_event`) is a test, so it checks its own outcome:

- Take every pointer position from the nodes (a card's global rect, a world target through the canvas transform), never from literals. The window a clip is captured in may not be the base resolution.
- Set `button_mask` on mouse motion while a button is held; drag code reads it.
- Wait for the scene to settle (cards dealt in, layout at rest) before the first input.
- End the clip by asserting the transition happened (a card left the hand, a job was queued, a hover index was set), and exit non-zero if it didn't. Run the clips headless, without `--write-movie`, in validation, so a clip that does nothing fails the build instead of "completing".
