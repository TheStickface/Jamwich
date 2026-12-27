class_name ArenaDirectionalSprite
extends Node2D
## Nearest-neighbor animated sprite wrapper with shadow and hit-flash support.
## Supports Ninja Adventure 4-dir 16x16 grids and horizontal boss strips.

const MODE_NONE := 0
const MODE_FOUR_DIR := 1
const MODE_STRIP := 2

var _mode: int = MODE_NONE
var _sprite: Sprite2D = null
var _shadow: Sprite2D = null

var _walk_tex: Texture2D = null
var _idle_tex: Texture2D = null
var _strip_tex: Texture2D = null
var _frame_count: int = 1
var _frame_w: int = 16
var _frame_h: int = 16

var _dir_col: int = 0  # 0=Down, 1=Up, 2=Left, 3=Right
var _anim_time: float = 0.0
var _fps: float = 9.0


func _ensure_nodes(target_size_px: float, shadow_y: float) -> void:
	if _shadow == null:
		_shadow = Sprite2D.new()
		_shadow.texture = ArenaSprites.get_shadow()
		_shadow.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		_shadow.modulate = Color(1.0, 1.0, 1.0, 0.45)
		add_child(_shadow)
	var shadow_scale := maxf(1.0, target_size_px * 0.65 / 12.0)
	_shadow.scale = Vector2(shadow_scale, shadow_scale)
	_shadow.position = Vector2(0.0, shadow_y)

	if _sprite == null:
		_sprite = Sprite2D.new()
		_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		_sprite.region_enabled = true
		add_child(_sprite)


func setup_four_dir(walk_tex: Texture2D, idle_tex: Texture2D, target_size_px: float) -> void:
	_mode = MODE_FOUR_DIR
	_walk_tex = walk_tex
	_idle_tex = idle_tex
	_frame_w = 16
	_frame_h = 16
	_frame_count = 4
	_fps = 9.0
	_anim_time = 0.0
	_dir_col = 0
	_ensure_nodes(target_size_px, target_size_px * 0.36)
	var s := target_size_px / 16.0
	_sprite.scale = Vector2(s, s)
	_sprite.position = Vector2(0.0, -target_size_px * 0.08)
	_apply_four_dir_frame(false)


func setup_boss_strip(
	strip_tex: Texture2D,
	frame_count: int,
	frame_w: int,
	frame_h: int,
	target_size_px: float
) -> void:
	_mode = MODE_STRIP
	_strip_tex = strip_tex
	_frame_count = maxi(1, frame_count)
	_frame_w = maxi(1, frame_w)
	_frame_h = maxi(1, frame_h)
	_fps = 8.0
	_anim_time = 0.0
	_ensure_nodes(target_size_px, target_size_px * 0.38)
	var s := target_size_px / float(maxi(_frame_w, _frame_h))
	_sprite.scale = Vector2(s, s)
	_sprite.position = Vector2(0.0, -target_size_px * 0.05)
	_sprite.texture = _strip_tex
	_sprite.region_rect = Rect2(0.0, 0.0, float(_frame_w), float(_frame_h))


## Puts a pixel hat on the sprite, drawn at the sprite's own pixel size.
func wear_hat(style: String) -> void:
	if _sprite != null and ArenaHat.STYLES.has(style):
		add_child(ArenaHat.create(style, _sprite.scale.x, _sprite.position.y - 6.0 * _sprite.scale.y))


func update_anim(delta: float, move_vec: Vector2, facing_dir: Vector2) -> void:
	if _sprite == null or _mode == MODE_NONE:
		return
	var moving := move_vec.length_squared() > 36.0
	var ref_dir := move_vec if moving else facing_dir
	if _mode == MODE_FOUR_DIR:
		if ref_dir.length_squared() > 0.01:
			if absf(ref_dir.x) > absf(ref_dir.y):
				_dir_col = 3 if ref_dir.x >= 0.0 else 2
			else:
				_dir_col = 0 if ref_dir.y >= 0.0 else 1
		if moving:
			_anim_time += delta * _fps
		else:
			_anim_time = 0.0
		_apply_four_dir_frame(moving)
	elif _mode == MODE_STRIP:
		_anim_time += delta * _fps
		var idx := int(_anim_time) % _frame_count
		_sprite.region_rect = Rect2(float(idx * _frame_w), 0.0, float(_frame_w), float(_frame_h))
		if absf(ref_dir.x) > 0.1:
			_sprite.flip_h = ref_dir.x < 0.0


func _apply_four_dir_frame(moving: bool) -> void:
	if not moving and _idle_tex != null:
		_sprite.texture = _idle_tex
		_sprite.region_rect = Rect2(float(_dir_col * 16), 0.0, 16.0, 16.0)
	else:
		_sprite.texture = _walk_tex
		var row := int(_anim_time) % _frame_count if moving else 0
		_sprite.region_rect = Rect2(float(_dir_col * 16), float(row * 16), 16.0, 16.0)


func set_flash(active: bool, blink_alpha: float = 1.0) -> void:
	if _sprite == null:
		return
	if active:
		_sprite.modulate = Color(2.4, 2.4, 2.4, blink_alpha)
	else:
		_sprite.modulate = Color(1.0, 1.0, 1.0, blink_alpha)
