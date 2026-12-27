class_name ArenaProjectile
extends Area2D
## Stylized 2D projectile with pierce tracking and optional boomerang return curve.

const BOUNCE_RANGE := 260.0

var direction: Vector2 = Vector2.RIGHT
var speed: float = 550.0
var damage: float = 12.0
var pierce_left: int = 1
var max_range: float = 500.0
var color: Color = Color("#50B7BA")
var radius: float = 7.0
var spin_speed: float = 10.0

var boomerang_target: Node2D = null
var boomerang_turn_time: float = 0.0
var sprite_id: String = ""
var arena: Node2D = null
var mods: Dictionary = {}  # weapon bonuses: chill_s, bounces, shards, shard_damage, ignore_id

var _distance_traveled: float = 0.0
var _age: float = 0.0
var _returning: bool = false
var _hit_ids: Dictionary = {}
var _bounces_left: int = 0
var _shards_left: int = 0
var _sprite: Sprite2D = null
var _frame_count: int = 1
var _frame_w: int = 16
var _frame_h: int = 16
var _spin_sprite: bool = false


func _ready() -> void:
	collision_layer = 0
	collision_mask = 2
	monitoring = true
	monitorable = false

	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = radius
	shape.shape = circle
	add_child(shape)

	_bounces_left = int(mods.get("bounces", 0))
	_shards_left = int(mods.get("shards", 0))
	if mods.has("ignore_id"):
		_hit_ids[int(mods["ignore_id"])] = true

	body_entered.connect(_on_body_entered)
	if ArenaSprites.has_projectile(sprite_id):
		var p_data := ArenaSprites.get_projectile(sprite_id)
		_frame_count = int(p_data.get("frames", 1))
		_frame_w = int(p_data.get("frame_w", 16))
		_frame_h = int(p_data.get("frame_h", 16))
		_spin_sprite = bool(p_data.get("spin", false)) or boomerang_turn_time > 0.0
		_sprite = Sprite2D.new()
		_sprite.texture = p_data["tex"] as Texture2D
		_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		_sprite.region_enabled = true
		_sprite.region_rect = Rect2(0.0, 0.0, float(_frame_w), float(_frame_h))
		var sc := 2.4 if boomerang_turn_time > 0.0 else 2.0
		_sprite.scale = Vector2(sc, sc)
		add_child(_sprite)
		rotation = direction.angle()
	queue_redraw()


func _physics_process(delta: float) -> void:
	_age += delta
	if _sprite == null or _spin_sprite:
		rotation += spin_speed * delta
	else:
		rotation = direction.angle()
	if _sprite != null and _frame_count > 1:
		var f_idx := int(_age * 12.0) % _frame_count
		_sprite.region_rect = Rect2(float(f_idx * _frame_w), 0.0, float(_frame_w), float(_frame_h))

	if boomerang_turn_time > 0.0 and is_instance_valid(boomerang_target):
		if not _returning and _age >= boomerang_turn_time:
			_returning = true
			_hit_ids.clear()
		if _returning:
			var to_target := boomerang_target.global_position - global_position
			if to_target.length() < 26.0 or _age > boomerang_turn_time * 4.5:
				queue_free()
				return
			direction = to_target.normalized()

	var step := direction * speed * delta
	global_position += step
	_distance_traveled += step.length()

	if not _returning and _distance_traveled >= max_range:
		if boomerang_turn_time > 0.0 and is_instance_valid(boomerang_target):
			_returning = true
			_hit_ids.clear()
		else:
			queue_free()


func _on_body_entered(body: Node2D) -> void:
	if body == null or not body.has_method("take_damage"):
		return
	var bid := body.get_instance_id()
	if _hit_ids.has(bid):
		return
	_hit_ids[bid] = true
	if mods.has("chill_s") and body is ArenaEnemy:
		(body as ArenaEnemy).apply_chill(float(mods["chill_s"]))
	body.call("take_damage", damage, direction * 120.0)
	_burst_into_shards(bid)
	pierce_left -= 1
	if pierce_left <= 0 and not _returning and not _try_bounce():
		queue_free()


## Once per shot. Deferred because hits arrive inside a physics callback.
func _burst_into_shards(hit_id: int) -> void:
	if _shards_left <= 0 or arena == null:
		return
	var shard_damage := damage * float(mods.get("shard_damage", 0.0))
	for i: int in range(_shards_left):
		var dir := direction.rotated(TAU * (float(i) + 0.5) / float(_shards_left))
		arena.call_deferred("spawn_projectile", global_position, dir, speed * 0.8, shard_damage, 1, color, 170.0, 0.0, sprite_id, {"ignore_id": hit_id})
	_shards_left = 0


func _try_bounce() -> bool:
	if _bounces_left <= 0 or arena == null:
		return false
	var best: ArenaEnemy = null
	var best_d2 := BOUNCE_RANGE * BOUNCE_RANGE
	for enemy: ArenaEnemy in arena.call("get_enemies") as Array[ArenaEnemy]:
		var d2 := global_position.distance_squared_to(enemy.global_position)
		if d2 < best_d2 and enemy.hp > 0.0 and not _hit_ids.has(enemy.get_instance_id()):
			best_d2 = d2
			best = enemy
	if best == null:
		return false
	_bounces_left -= 1
	pierce_left = 1
	direction = (best.global_position - global_position).normalized()
	_distance_traveled = 0.0
	max_range = BOUNCE_RANGE * 1.2
	return true


func _draw() -> void:
	if _sprite != null:
		return
	var outline := color.lightened(0.35)
	if boomerang_turn_time > 0.0:
		var pts := PackedVector2Array([
			Vector2(radius * 1.45, 0.0),
			Vector2(-radius * 0.85, -radius * 1.05),
			Vector2(-radius * 0.85, radius * 1.05),
		])
		draw_colored_polygon(pts, color)
		draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[0]]), outline, 2.0, true)
	else:
		var diamond := PackedVector2Array([
			Vector2(radius * 1.25, 0.0),
			Vector2(0.0, -radius * 0.72),
			Vector2(-radius * 1.0, 0.0),
			Vector2(0.0, radius * 0.72),
		])
		draw_colored_polygon(diamond, color)
		draw_polyline(PackedVector2Array([diamond[0], diamond[1], diamond[2], diamond[3], diamond[0]]), outline, 1.5, true)
