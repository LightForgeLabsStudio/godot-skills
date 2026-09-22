# Art

## UI art or world art

The node for a piece of art depends on which tree it lives in, not on what it depicts.

- **In the UI** (a `Control` tree, usually under a `CanvasLayer`): cards, panels, buttons, icons, portraits. These need layout, theme, GUI input and tooltips, which only `Control`s get.
  - A frame or panel that stretches: `NinePatchRect`, or a `StyleBoxTexture` in the theme. Set the patch margins so the corners stay crisp at any size.
  - A picture (a card's illustration, an icon): `TextureRect`, with `expand_mode` and `stretch_mode` set for how it should fill its box.
  - Per-type looks (a crop card's green frame, a harvest card's gold one): one theme type variation per type, each with its own `StyleBoxTexture`. The card scene sets `theme_type_variation`, and no script picks textures.
- **In the world** (a `Node2D` tree under a `Camera2D`): crops, buildings, characters, ground.
  - `Sprite2D` for a still image, `AnimatedSprite2D` with `SpriteFrames` for frame animation, and `TileMapLayer` with a `TileSet` for ground and anything laid out on a grid.
  - Put sprites that share a sheet in one atlas texture, with `region_rect` or `AtlasTexture`.

Placeholder shapes (`Polygon2D`, `ColorRect`) are fine until the art exists. When the art arrives, swap the node and keep the scene's structure and script.

## Pixel art

Pixel art blurs and shimmers unless the project is set up for it. Check these against the project's pinned Godot version's docs before relying on them:

- Filter textures with the nearest neighbour: project setting `rendering/textures/canvas_textures/default_texture_filter` = `Nearest`, or per node with `texture_filter`.
- Snap 2D transforms and vertices to whole pixels (`rendering/2d/snap/snap_2d_transforms_to_pixel`, `rendering/2d/snap/snap_2d_vertices_to_pixel`) if sprites shimmer as they move.
- Scaling to the window: whole-number scale factors keep pixels square. The stretch `scale_mode` setting (`fractional` or `integer`) decides this, alongside the stretch `mode` and `aspect`. The base resolution has to divide into the target window sizes for integer scaling to fill the screen, so choose it before the art is drawn.
- Author fonts for pixel art as pixel fonts at their native size, or keep UI text in a smooth font at a size that stays readable.
