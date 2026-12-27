class_name ArenaMeadowBg
extends Node2D
## Endless meadow. Draws only the tiles around the camera's view. Grass tufts are picked by hashing the
## tile coordinates, so any spot looks the same each time the player comes back to it.

const TILE_SRC_SIZE := 16.0
const TILE_DRAW_SIZE := 40.0
const MARGIN_TILES := 2  # extra tiles past the screen edge, which also covers screen shake
const TUFT_ONE_IN := 14
const TUFT_SEED := 42026
const TUFT_SRC := Rect2(16.0, 112.0, TILE_SRC_SIZE, TILE_SRC_SIZE)
const GRASS := Color(116.0 / 255.0, 163.0 / 255.0, 52.0 / 255.0)
const GRASS_TINT := Color(0.82, 0.86, 0.82)

var visible_tiles: Rect2i = Rect2i()
var _tween: Tween = null


func _ready() -> void:
	z_index = -10
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST


## Call whenever the camera moves. Redraws only when the view reaches a new row or column of tiles.
func show_view(view: Rect2) -> void:
	var first := Vector2i((view.position / TILE_DRAW_SIZE).floor())
	var last := Vector2i((view.end / TILE_DRAW_SIZE).floor())
	var tiles := Rect2i(first, last - first + Vector2i.ONE).grow(MARGIN_TILES)
	if tiles != visible_tiles:
		visible_tiles = tiles
		queue_redraw()


## Tints only the ground, so heroes, enemies and gems keep full contrast at every hour.
func set_time_of_day(tint: Color, fade_s: float) -> void:
	if _tween != null:
		_tween.kill()
	if fade_s <= 0.0:
		modulate = tint
		return
	_tween = create_tween()
	_tween.tween_property(self, "modulate", tint, fade_s)


static func has_tuft(tile: Vector2i) -> bool:
	return hash(Vector3i(tile.x, tile.y, TUFT_SEED)) % TUFT_ONE_IN == 0


func _draw() -> void:
	var ground := Rect2(Vector2(visible_tiles.position) * TILE_DRAW_SIZE, Vector2(visible_tiles.size) * TILE_DRAW_SIZE)
	var field_tex := ArenaSprites.get_tileset_field()
	if field_tex == null:
		draw_rect(ground, ArenaPalette.ground().darkened(0.28), true)
		return
	draw_rect(ground, GRASS * GRASS_TINT, true)
	for ty: int in range(visible_tiles.position.y, visible_tiles.end.y):
		for tx: int in range(visible_tiles.position.x, visible_tiles.end.x):
			if has_tuft(Vector2i(tx, ty)):
				var dst := Rect2(Vector2(tx, ty) * TILE_DRAW_SIZE, Vector2.ONE * TILE_DRAW_SIZE)
				draw_texture_rect_region(field_tex, dst, TUFT_SRC, GRASS_TINT)
