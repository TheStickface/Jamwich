class_name ArenaEnemy
extends CharacterBody2D
## Top-down enemy driven by an ArenaEnemyDef (the "enemy" and "boss" kinds).

signal died(enemy: ArenaEnemy, death_pos: Vector2, xp_value: int, is_boss: bool)

var def: ArenaEnemyDef = null
var target: Node2D = null

var hp: float = 30.0
var max_hp: float = 30.0
var move_speed: float = 95.0
var contact_damage: float = 8.0
var xp_value: int = 10
var radius: float = 16.0
var base_color: Color = Color("#47854A")
var is_boss: bool = false
var shape_kind: String = "circle"

var _flash_timer: float = 0.0
var _knockback: Vector2 = Vector2.ZERO
var _alive: bool = true
var _spawn_damage_cb: Callable = Callable()
var _sprite: ArenaDirectionalSprite = null
var _chill_timer: float = 0.0
var _fancy_hat: String = ""

const FANCY_HATS: Array[String] = ["tophat", "party", "crown"]
const CHILL_SPEED_MULT := 0.55
const CHILL_BOSS_SPEED_MULT := 0.85


func setup(enemy_def: ArenaEnemyDef, player_target: Node2D, hp_scale: float = 1.0, on_damaged: Callable = Callable()) -> void:
	def = enemy_def
	target = player_target
	max_hp = enemy_def.max_hp * hp_scale
	hp = max_hp
	move_speed = enemy_def.speed
	contact_damage = enemy_def.contact_damage
	xp_value = enemy_def.xp_value
	radius = enemy_def.radius
	base_color = ArenaPalette.parse_hex(enemy_def.color_hex, ArenaPalette.ground())
	is_boss = enemy_def.is_boss
	shape_kind = enemy_def.shape
	_spawn_damage_cb = on_damaged


## Fancy enemies found a hat: bigger, tougher, and worth more XP. Call before adding to the tree.
func make_fancy() -> void:
	_fancy_hat = FANCY_HATS[randi() % FANCY_HATS.size()]
	max_hp *= 2.6
	hp = max_hp
	xp_value = int(round(float(xp_value) * 2.6))
	radius *= 1.3


func is_fancy() -> bool:
	return not _fancy_hat.is_empty()


func apply_chill(duration_s: float) -> void:
	_chill_timer = maxf(_chill_timer, duration_s)
	modulate = ArenaPalette.water_light().lightened(0.35)


func _ready() -> void:
	collision_layer = 2
	collision_mask = 0
	var col := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = radius
	col.shape = circle
	add_child(col)
	if def != null and ArenaSprites.has_boss(def.sprite_id):
		var b_data := ArenaSprites.get_boss(def.sprite_id)
		_sprite = ArenaDirectionalSprite.new()
		_sprite.name = "BossSprite"
		_sprite.setup_boss_strip(
			b_data["tex"] as Texture2D,
			int(b_data["frames"]),
			int(b_data["frame_w"]),
			int(b_data["frame_h"]),
			radius * 2.45
		)
		add_child(_sprite)
	elif def != null and ArenaSprites.has_enemy(def.sprite_id):
		_sprite = ArenaDirectionalSprite.new()
		_sprite.name = "EnemySprite"
		_sprite.setup_four_dir(ArenaSprites.get_enemy_sheet(def.sprite_id), null, radius * 2.6)
		add_child(_sprite)
	if is_fancy():
		if _sprite != null:
			_sprite.wear_hat(_fancy_hat)
		else:
			add_child(ArenaHat.create(_fancy_hat, radius / 8.0, -radius * 0.8))
	queue_redraw()


func _physics_process(delta: float) -> void:
	if not _alive:
		return
	if _flash_timer > 0.0:
		_flash_timer = maxf(0.0, _flash_timer - delta)
		queue_redraw()

	var steer := Vector2.ZERO
	if is_instance_valid(target):
		var diff := target.global_position - global_position
		if diff.length() > 1.0:
			steer = diff.normalized() * move_speed
	if _chill_timer > 0.0:
		_chill_timer -= delta
		steer *= CHILL_BOSS_SPEED_MULT if is_boss else CHILL_SPEED_MULT
		if _chill_timer <= 0.0:
			modulate = Color.WHITE

	_knockback = _knockback.move_toward(Vector2.ZERO, 520.0 * delta)
	velocity = steer + _knockback
	move_and_slide()

	if _sprite != null:
		_sprite.update_anim(delta, velocity, steer)
		_sprite.set_flash(_flash_timer > 0.0)


func take_damage(amount: float, impulse: Vector2 = Vector2.ZERO) -> void:
	if not _alive:
		return
	hp -= amount
	_flash_timer = 0.09
	_knockback += impulse * (0.2 if is_boss else 1.0)
	if _spawn_damage_cb.is_valid():
		_spawn_damage_cb.call(global_position + Vector2(0.0, -radius - (26.0 if is_boss else 14.0)), int(round(amount)), is_boss)
	if hp <= 0.0:
		_alive = false
		died.emit(self, global_position, xp_value, is_boss)
		queue_free()
		return
	queue_redraw()


func _draw() -> void:
	if _sprite == null:
		var fill := Color.WHITE if _flash_timer > 0.0 else base_color
		var outline := fill.darkened(0.45)

		# Ground shadow
		draw_circle(Vector2(0.0, radius * 0.25), radius * 0.92, Color(0, 0, 0, 0.22))

		match shape_kind:
			"diamond":
				var pts := PackedVector2Array([
					Vector2(0.0, -radius * 1.15),
					Vector2(radius * 1.05, 0.0),
					Vector2(0.0, radius * 1.15),
					Vector2(-radius * 1.05, 0.0),
				])
				draw_colored_polygon(pts, fill)
				draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[3], pts[0]]), outline, 2.5, true)
			"square":
				var r := radius * 0.92
				var rect := Rect2(-r, -r, r * 2.0, r * 2.0)
				draw_rect(rect, fill, true)
				draw_rect(rect, outline, false, 3.0)
			"hex":
				var pts_h := PackedVector2Array()
				for i: int in range(6):
					var ang := float(i) * TAU / 6.0
					pts_h.append(Vector2(cos(ang), sin(ang)) * radius)
				draw_colored_polygon(pts_h, fill)
				pts_h.append(pts_h[0])
				draw_polyline(pts_h, outline, 3.5, true)
			_:
				draw_circle(Vector2.ZERO, radius, fill)
				draw_arc(Vector2.ZERO, radius, 0.0, TAU, 24, outline, 2.5, true)

		# Stylized eyes
		var eye_offset_x := radius * 0.34
		var eye_y := -radius * 0.14
		var eye_r := maxf(2.2, radius * 0.17)
		draw_circle(Vector2(-eye_offset_x, eye_y), eye_r, Color("#182026"))
		draw_circle(Vector2(eye_offset_x, eye_y), eye_r, Color("#182026"))

	# Boss or damaged HP bar
	if is_boss or hp < max_hp:
		var bw := radius * 2.0
		var bh := 5.0 if not is_boss else 7.0
		var by := -radius - (14.0 if is_boss else 10.0)
		draw_rect(Rect2(-bw * 0.5, by, bw, bh), Color(0.08, 0.1, 0.12, 0.8), true)
		var pct := clampf(hp / max_hp, 0.0, 1.0)
		var bar_col := Color("#FD9F07") if is_boss else Color("#E05A47")
		draw_rect(Rect2(-bw * 0.5, by, bw * pct, bh), bar_col, true)
