class_name ArenaPlayer
extends CharacterBody2D
## Playable survivor with dash, stats, auto-weapons and relics.

signal hp_changed(current: float, max_value: float)
signal xp_changed(current: int, next_level: int, level: int)
signal leveled_up(new_level: int)
signal loadout_changed(weapons: Array[Dictionary], relics: Array[ArenaRelicDef])
signal died()
signal dashed()
signal hurt()
signal weapon_fired(attack_kind: String)

var hero_def: ArenaHeroDef = null
var arena: Node2D = null

var base_max_hp: float = 100.0
var hp: float = 100.0
var base_speed: float = 255.0
var base_pickup_radius: float = 95.0
var body_color: Color = Color("#50B7BA")
var hat_style: String = "beanie"
var radius: float = 18.0

var level: int = 1
var xp: int = 0
var xp_to_next: int = 35

var equipped_weapons: Array[Dictionary] = []  # {def, level, timer, behavior, perks, ...} see ArenaWeaponSystem
var relics: Array[ArenaRelicDef] = []

var last_move_dir: Vector2 = Vector2.RIGHT
var _invuln_timer: float = 0.0
var _dash_timer: float = 0.0
var _dash_cooldown: float = 0.0
var _dash_dir: Vector2 = Vector2.RIGHT
var _alive: bool = true
var _sprite: ArenaDirectionalSprite = null
var _weapons: ArenaWeaponSystem = ArenaWeaponSystem.new()

const XP_GROWTH := 1.13
const XP_STEP := 14.0
const DASH_DURATION := 0.16
const DASH_COOLDOWN_S := 1.45
const DASH_SPEED_MULT := 2.9
## move_and_slide() keeps enemy bodies just outside the player, so a touch is a small gap, never an overlap.
const CONTACT_REACH := 2.0


func setup(def: ArenaHeroDef, owner_arena: Node2D) -> void:
	hero_def = def
	arena = owner_arena
	base_max_hp = def.max_hp
	hp = base_max_hp
	base_speed = def.speed
	base_pickup_radius = def.pickup_radius
	body_color = ArenaPalette.parse_hex(def.color_hex, ArenaPalette.water_light())
	hat_style = def.hat_style
	level = 1
	xp = 0
	xp_to_next = 35
	equipped_weapons.clear()
	relics.clear()
	_alive = true

	var start_w := ArenaContent.get_weapon(def.starting_weapon)
	if start_w == null:
		start_w = ArenaContent.get_weapon("pulse_blaster")
	if start_w != null:
		add_or_upgrade_weapon(start_w)


func _ready() -> void:
	z_index = 1  # stay visible inside a crowd
	collision_layer = 1
	collision_mask = 2
	var col := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = radius
	col.shape = circle
	add_child(col)
	if hero_def != null and ArenaSprites.has_hero(hero_def.sprite_id):
		var h_data := ArenaSprites.get_hero(hero_def.sprite_id)
		_sprite = ArenaDirectionalSprite.new()
		_sprite.name = "HeroSprite"
		_sprite.setup_four_dir(h_data["walk"] as Texture2D, h_data["idle"] as Texture2D, radius * 2.55)
		add_child(_sprite)
		_sprite.wear_hat(hat_style)
	hp_changed.emit(hp, get_max_hp())
	xp_changed.emit(xp, xp_to_next, level)
	queue_redraw()


func _physics_process(delta: float) -> void:
	if not _alive:
		return

	if _invuln_timer > 0.0:
		_invuln_timer = maxf(0.0, _invuln_timer - delta)
		queue_redraw()
	if _dash_cooldown > 0.0:
		_dash_cooldown = maxf(0.0, _dash_cooldown - delta)

	var move_vec := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if move_vec.length() > 0.05:
		last_move_dir = move_vec.normalized()

	if Input.is_action_just_pressed("dash") and _dash_cooldown <= 0.0 and _dash_timer <= 0.0:
		_dash_timer = DASH_DURATION
		_dash_cooldown = DASH_COOLDOWN_S
		_invuln_timer = maxf(_invuln_timer, DASH_DURATION + 0.1)
		_dash_dir = last_move_dir
		_weapons.on_dash(equipped_weapons)
		dashed.emit()

	var cur_speed := get_move_speed()
	if _dash_timer > 0.0:
		_dash_timer = maxf(0.0, _dash_timer - delta)
		velocity = _dash_dir * cur_speed * DASH_SPEED_MULT
	else:
		velocity = move_vec * cur_speed

	move_and_slide()

	_check_contact_damage()
	if arena != null:
		_weapons.tick(delta, self, arena, equipped_weapons)
	if _sprite != null:
		var blink := _invuln_timer > 0.0 and int(_invuln_timer * 20.0) % 2 == 0
		_sprite.update_anim(delta, velocity, last_move_dir)
		_sprite.set_flash(blink)


func _check_contact_damage() -> void:
	if _invuln_timer > 0.0 or arena == null:
		return
	var enemies_list: Array[ArenaEnemy] = arena.call("get_enemies") as Array[ArenaEnemy]
	for e: ArenaEnemy in enemies_list:
		if not is_instance_valid(e):
			continue
		var min_dist := radius + e.radius + CONTACT_REACH
		if global_position.distance_squared_to(e.global_position) <= min_dist * min_dist:
			take_damage(e.contact_damage)
			break


func add_or_upgrade_weapon(def: ArenaWeaponDef) -> void:
	for slot: Dictionary in equipped_weapons:
		if (slot["def"] as ArenaWeaponDef).id == def.id:
			slot["level"] = int(slot["level"]) + 1
			loadout_changed.emit(equipped_weapons, relics)
			return

	var behavior_node: Node = null
	if def.attack_kind == "custom" and not def.behavior_script_path.is_empty():
		if ResourceLoader.exists(def.behavior_script_path):
			var loaded: Resource = ResourceLoader.load(def.behavior_script_path, "", ResourceLoader.CACHE_MODE_REUSE)
			if loaded is GDScript and (loaded as GDScript).can_instantiate():
				var inst: Variant = (loaded as GDScript).new()
				if inst is ArenaWeaponBehavior:
					behavior_node = inst as ArenaWeaponBehavior
					add_child(behavior_node)

	equipped_weapons.append({
		"def": def,
		"level": 1,
		"timer": 0.08,
		"behavior": behavior_node,
		"perks": [] as Array[String],
	})
	loadout_changed.emit(equipped_weapons, relics)


## The slot dictionary for an owned weapon, or an empty one.
func get_weapon_slot(weapon_id: String) -> Dictionary:
	for slot: Dictionary in equipped_weapons:
		if (slot["def"] as ArenaWeaponDef).id == weapon_id:
			return slot
	return {}


func add_weapon_perk(weapon_id: String, perk_id: String) -> void:
	var slot := get_weapon_slot(weapon_id)
	if slot.is_empty() or not ArenaWeaponMastery.PERKS.has(perk_id) or (slot["perks"] as Array[String]).has(perk_id):
		return
	(slot["perks"] as Array[String]).append(perk_id)
	loadout_changed.emit(equipped_weapons, relics)


func heal(amount: float) -> void:
	if not _alive or amount <= 0.0:
		return
	hp = minf(get_max_hp(), hp + amount)
	hp_changed.emit(hp, get_max_hp())


func add_relic(relic: ArenaRelicDef) -> void:
	relics.append(relic)
	var old_max := get_max_hp() - float(relic.stat_modifiers.get("max_hp", 0.0))
	var heal_amt := float(relic.stat_modifiers.get("heal", 0.0))
	if heal_amt > 0.0:
		hp = minf(get_max_hp(), hp + heal_amt)
	elif get_max_hp() > old_max:
		hp = minf(get_max_hp(), hp + (get_max_hp() - old_max))
	hp_changed.emit(hp, get_max_hp())
	loadout_changed.emit(equipped_weapons, relics)


func get_max_hp() -> float:
	var total := base_max_hp
	for r: ArenaRelicDef in relics:
		total += float(r.stat_modifiers.get("max_hp", 0.0))
	return maxf(10.0, total)


func get_move_speed() -> float:
	var mult := 1.0
	for r: ArenaRelicDef in relics:
		mult += float(r.stat_modifiers.get("speed_mult", 0.0))
	return maxf(80.0, base_speed * mult)


func get_damage_mult() -> float:
	var mult := 1.0
	for r: ArenaRelicDef in relics:
		mult += float(r.stat_modifiers.get("damage_mult", 0.0))
	return maxf(0.25, mult)


func get_cooldown_mult() -> float:
	var mult := 1.0
	for r: ArenaRelicDef in relics:
		mult += float(r.stat_modifiers.get("cooldown_mult", 0.0))
	return maxf(0.35, mult)


func get_pickup_radius() -> float:
	var total := base_pickup_radius
	for r: ArenaRelicDef in relics:
		total += float(r.stat_modifiers.get("pickup_radius", 0.0))
	return maxf(30.0, total)


func get_dash_ready_ratio() -> float:
	if _dash_cooldown <= 0.0:
		return 1.0
	return clampf(1.0 - _dash_cooldown / DASH_COOLDOWN_S, 0.0, 1.0)


func take_damage(amount: float) -> void:
	if not _alive or _invuln_timer > 0.0:
		return
	hp = maxf(0.0, hp - amount)
	_invuln_timer = 0.55
	hp_changed.emit(hp, get_max_hp())
	hurt.emit()
	if arena != null:
		arena.call("add_screen_shake", 6.0)
	queue_redraw()
	if hp <= 0.0:
		_alive = false
		died.emit()


func gain_xp(amount: int) -> void:
	if not _alive:
		return
	xp += amount
	while xp >= xp_to_next:
		xp -= xp_to_next
		level += 1
		xp_to_next = int(round(float(xp_to_next) * XP_GROWTH + XP_STEP))
		leveled_up.emit(level)
	xp_changed.emit(xp, xp_to_next, level)


func _draw() -> void:
	if _sprite != null:
		return
	var blink := _invuln_timer > 0.0 and int(_invuln_timer * 20.0) % 2 == 0
	var fill := Color.WHITE if blink else body_color
	var outline := ArenaPalette.conductor()

	# Ground shadow
	draw_circle(Vector2(0.0, radius * 0.28), radius * 0.95, Color(0, 0, 0, 0.26))
	# Body
	draw_circle(Vector2.ZERO, radius, fill)
	draw_arc(Vector2.ZERO, radius, 0.0, TAU, 28, outline, 3.0, true)

	# Hat style
	match hat_style:
		"crown":
			var pts := PackedVector2Array([
				Vector2(-12, -13), Vector2(-9, -25), Vector2(-2, -17),
				Vector2(0, -27), Vector2(4, -17), Vector2(10, -25), Vector2(12, -13),
			])
			draw_colored_polygon(pts, ArenaPalette.hero_accent())
		"antenna":
			draw_line(Vector2(0, -radius), Vector2(0, -radius - 13), outline, 2.5, true)
			draw_circle(Vector2(0, -radius - 15), 4.0, ArenaPalette.hero_accent())
		"beanie":
			draw_arc(Vector2(0, -10), 13.0, PI, TAU, 16, ArenaPalette.water_dark(), 6.0, true)
		_:
			pass

	# Eyes
	draw_circle(Vector2(-5.5, -2.0), 2.8, Color("#182026"))
	draw_circle(Vector2(5.5, -2.0), 2.8, Color("#182026"))
