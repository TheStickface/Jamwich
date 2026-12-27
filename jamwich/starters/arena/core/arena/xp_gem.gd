class_name ArenaXpGem
extends Area2D
## Glowing XP shard that magnetizes to the player within pickup radius.

signal picked_up(is_boss_gem: bool)

var xp_value: int = 10
var color: Color = Color("#50B7BA")
var target: Node2D = null
var is_boss_gem: bool = false

var _magnetized: bool = false
var _speed: float = 120.0
var _bob_phase: float = 0.0
var _sprite: Sprite2D = null


func _ready() -> void:
	collision_layer = 0
	collision_mask = 0
	monitoring = false
	monitorable = false
	_bob_phase = randf() * TAU
	var gem_tex := ArenaSprites.get_gem(is_boss_gem)
	if gem_tex != null:
		_sprite = Sprite2D.new()
		_sprite.texture = gem_tex
		_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		var sc := 1.65 if is_boss_gem else 1.15
		_sprite.scale = Vector2(sc, sc)
		add_child(_sprite)
	queue_redraw()


func _physics_process(delta: float) -> void:
	_bob_phase += delta * 5.0
	if _sprite != null:
		_sprite.position.y = sin(_bob_phase) * 2.5
	if not is_instance_valid(target):
		return
	var pickup_radius := float(target.call("get_pickup_radius"))
	var diff := target.global_position - global_position
	var dist := diff.length()
	if dist <= pickup_radius:
		_magnetized = true
	if _magnetized:
		_speed = minf(680.0, _speed + 900.0 * delta)
		global_position += diff.normalized() * _speed * delta
		if dist < 24.0:
			target.call("gain_xp", xp_value)
			picked_up.emit(is_boss_gem)
			queue_free()


func magnetize() -> void:
	_magnetized = true
	set_awake(true)


## Sleeping gems are neither drawn nor ticked. A gem already flying to the player never sleeps.
func set_awake(awake: bool) -> void:
	visible = awake or _magnetized
	set_physics_process(visible)


func _draw() -> void:
	if _sprite != null:
		return
	var s := 6.5 + sin(_bob_phase) * 0.8
	var pts := PackedVector2Array([
		Vector2(0.0, -s * 1.25),
		Vector2(s, 0.0),
		Vector2(0.0, s * 1.25),
		Vector2(-s, 0.0),
	])
	draw_colored_polygon(pts, color)
	draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[3], pts[0]]), color.lightened(0.45), 1.5, true)
