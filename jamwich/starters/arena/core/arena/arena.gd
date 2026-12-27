class_name JamArena
extends Node2D
## The run: player, enemies, projectiles and drafts. Its public functions are what custom weapons call.

signal hud_state_changed(state: Dictionary)
signal level_up_choices_ready(choices: Array[Dictionary])
signal run_finished(summary: Dictionary)
signal sfx_requested(sfx_id: String)
signal boss_state_changed(active: bool)
signal announced(title: String, subtitle: String)

const UPKEEP_INTERVAL_S := 0.25
const PHASE_HEAL := 0.35

var player: ArenaPlayer = null
var camera: Camera2D = null

var director: ArenaWaveDirector = ArenaWaveDirector.new()
var _entities_layer: Node2D = null
var _enemies: Array[ArenaEnemy] = []
var _vfx: ArenaVfx = null
var _bg: ArenaMeadowBg = null

var _running: bool = false
var _elapsed_s: float = 0.0
var _kills: int = 0
var _shake_amount: float = 0.0
var _pending_level_ups: int = 0
var _pending_masteries: Array[String] = []  # weapon ids waiting for a bonus pick
var _draft_open: bool = false
var _hud_emit_timer: float = 0.0
var _upkeep_timer: float = 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_bg = ArenaMeadowBg.new()
	_bg.name = "MeadowBg"
	add_child(_bg)

	_vfx = ArenaVfx.new()
	_vfx.name = "Vfx"
	add_child(_vfx)

	_entities_layer = Node2D.new()
	_entities_layer.name = "Entities"
	add_child(_entities_layer)

	camera = Camera2D.new()
	camera.enabled = true
	# The engine's default limits sit 10,000,000 px out, far past anything a run can reach.
	add_child(camera)
	get_viewport().size_changed.connect(_refresh_ground)
	_refresh_ground()


func start_run(hero_id: String) -> void:
	_clear_run()
	ArenaContent.ensure_loaded()
	var hero := ArenaContent.get_hero(hero_id)
	if hero == null:
		var ids := ArenaContent.get_sorted_hero_ids()
		if ids.is_empty():
			push_error("JamArena: no heroes registered.")
			return
		hero = ArenaContent.get_hero(ids[0])

	player = ArenaPlayer.new()
	player.name = "Player"
	player.setup(hero, self)
	player.position = Vector2.ZERO
	player.hp_changed.connect(func(_c: float, _m: float) -> void: _emit_hud())
	player.xp_changed.connect(func(_c: int, _n: int, _l: int) -> void: _emit_hud())
	player.leveled_up.connect(_on_player_leveled_up)
	player.loadout_changed.connect(func(_w: Array[Dictionary], _r: Array[ArenaRelicDef]) -> void: _emit_hud())
	player.died.connect(func() -> void: _finish_run(false))
	player.dashed.connect(func() -> void: sfx_requested.emit("dash"))
	player.hurt.connect(func() -> void: sfx_requested.emit("hurt"))
	player.weapon_fired.connect(func(kind: String) -> void:
		sfx_requested.emit("nova" if kind == "nova" else "shoot")
	)
	_entities_layer.add_child(player)

	camera.position = player.position
	_refresh_ground()
	director.reset()
	_running = true
	_elapsed_s = 0.0
	_kills = 0
	_pending_level_ups = 0
	_pending_masteries.clear()
	_draft_open = false
	_hud_emit_timer = 0.0

	_bg.set_time_of_day(Color.WHITE, 0.0)
	ArenaContent.emit("run_start", {"hero_id": hero.id})
	director.start(self)
	_emit_hud()


func _clear_run() -> void:
	_running = false
	_enemies.clear()
	_vfx.clear()
	for child: Node in _entities_layer.get_children():
		child.queue_free()
	player = null


func _process(delta: float) -> void:
	if not _running or not is_instance_valid(player):
		return

	_elapsed_s += delta
	_hud_emit_timer += delta

	if _shake_amount > 0.0:
		_shake_amount = maxf(0.0, _shake_amount - 22.0 * delta)
		camera.offset = Vector2(randf_range(-_shake_amount, _shake_amount), randf_range(-_shake_amount, _shake_amount))
	else:
		camera.offset = Vector2.ZERO
	camera.position = camera.position.lerp(player.global_position, minf(1.0, delta * 9.0))
	_refresh_ground()
	_upkeep_timer -= delta
	if _upkeep_timer <= 0.0:
		_upkeep_timer = UPKEEP_INTERVAL_S
		_tend_world()

	if director.tick(delta, self):
		_finish_run(true)
	if _hud_emit_timer >= 0.08:
		_hud_emit_timer = 0.0
		_emit_hud()


func has_live_boss() -> bool:
	for e: ArenaEnemy in _enemies:
		if is_instance_valid(e) and e.is_boss:
			return true
	return false


func _refresh_ground() -> void:
	_bg.show_view(ArenaWorldWindow.view_rect(camera))


## Enemies the player outran rejoin from the spawn ring, keeping their HP. Distant gems sleep until approached.
func _tend_world() -> void:
	var view := ArenaWorldWindow.view_rect(camera)
	for e: ArenaEnemy in get_enemies():
		if not ArenaWorldWindow.is_active(view, e.global_position):
			e.global_position = random_edge_spawn(0.0)
	for child: Node in _entities_layer.get_children():
		if child is ArenaXpGem:
			(child as ArenaXpGem).set_awake(ArenaWorldWindow.is_active(view, (child as ArenaXpGem).global_position))


## A random off-screen spot just past the edge of the view, at least min_dist from the player.
func random_edge_spawn(min_dist: float) -> Vector2:
	var origin := player.global_position if is_instance_valid(player) else camera.global_position
	return ArenaWorldWindow.random_spawn(ArenaWorldWindow.view_rect(camera), origin, min_dist)


# ---- Public Slice & ArenaWeaponBehavior API ----

func spawn_projectile(
	origin: Vector2,
	dir: Vector2,
	speed: float,
	damage: float,
	pierce: int,
	color: Color,
	max_range: float,
	boomerang_turn_time: float = 0.0,
	sprite_id: String = "",
	mods: Dictionary = {}
) -> ArenaProjectile:
	var proj := ArenaProjectile.new()
	proj.global_position = origin
	proj.direction = dir.normalized() if dir.length() > 0.001 else Vector2.RIGHT
	proj.speed = speed
	proj.damage = damage
	proj.pierce_left = pierce
	proj.color = color
	proj.max_range = max_range
	proj.sprite_id = sprite_id
	proj.arena = self
	proj.mods = mods
	if boomerang_turn_time > 0.0 and is_instance_valid(player):
		proj.boomerang_target = player
		proj.boomerang_turn_time = boomerang_turn_time
		proj.radius = 10.0
	_entities_layer.add_child(proj)
	return proj


func spawn_nova(origin: Vector2, radius: float, damage: float, color: Color, sprite_id: String = "", mods: Dictionary = {}) -> void:
	_vfx.add_nova(origin, radius, color, sprite_id)
	var r2 := radius * radius
	for e: ArenaEnemy in get_enemies():
		if not is_instance_valid(e):
			continue
		var diff := e.global_position - origin
		if diff.length_squared() <= r2 + e.radius * e.radius:
			var push := diff.normalized() * 210.0 if diff.length() > 0.1 else Vector2.RIGHT * 210.0
			if mods.has("chill_s"):
				e.apply_chill(float(mods["chill_s"]))
			e.take_damage(damage, push)
	if bool(mods.get("tidy", false)):
		for child: Node in _entities_layer.get_children():
			if child is ArenaXpGem and (child as ArenaXpGem).global_position.distance_squared_to(origin) <= r2:
				(child as ArenaXpGem).magnetize()


func spawn_enemy(enemy_id: String, pos: Vector2, fancy: bool = false) -> ArenaEnemy:
	var def := ArenaContent.get_enemy(enemy_id)
	if def == null or not is_instance_valid(player):
		return null
	var e := ArenaEnemy.new()
	e.setup(def, player, director.get_enemy_hp_mult(), _spawn_damage_popup)
	if fancy and not def.is_boss:
		e.make_fancy()
	e.global_position = pos
	e.died.connect(_on_enemy_died)
	_entities_layer.add_child(e)
	_enemies.append(e)
	if def.is_boss:
		boss_state_changed.emit(true)
	return e


func get_enemies() -> Array[ArenaEnemy]:
	var alive: Array[ArenaEnemy] = []
	for e: ArenaEnemy in _enemies:
		if is_instance_valid(e):
			alive.append(e)
	_enemies = alive
	# A copy: callers loop over this while kills remove entries from _enemies.
	return alive.duplicate()


func get_nearest_enemy(origin: Vector2, max_range: float = 9999.0) -> ArenaEnemy:
	var best: ArenaEnemy = null
	var best_d2 := max_range * max_range
	for e: ArenaEnemy in get_enemies():
		var d2 := origin.distance_squared_to(e.global_position)
		if d2 < best_d2:
			best_d2 = d2
			best = e
	return best


func add_screen_shake(amount: float) -> void:
	_shake_amount = maxf(_shake_amount, amount)


func spawn_floating_text(pos: Vector2, text: String, color: Color) -> void:
	_vfx.add_text(pos, text, color)


func _spawn_damage_popup(pos: Vector2, amount: int, is_boss_hit: bool) -> void:
	var col := ArenaPalette.hero_accent() if is_boss_hit else Color.WHITE
	spawn_floating_text(pos + Vector2(randf_range(-8.0, 8.0), 0.0), str(amount), col)
	sfx_requested.emit("hit_boss" if is_boss_hit else "hit")


func _on_enemy_died(enemy: ArenaEnemy, death_pos: Vector2, xp_val: int, is_boss_unit: bool) -> void:
	_enemies.erase(enemy)
	_kills += 1
	ArenaContent.emit("enemy_killed", {"enemy_id": enemy.def.id, "is_boss": is_boss_unit, "fancy": enemy.is_fancy()})
	var gem := ArenaXpGem.new()
	gem.xp_value = xp_val
	gem.color = ArenaPalette.conductor() if is_boss_unit else ArenaPalette.water_light()
	gem.target = player
	gem.is_boss_gem = is_boss_unit
	gem.global_position = death_pos
	gem.picked_up.connect(func(_b: bool) -> void: sfx_requested.emit("xp"))
	# Deferred: projectile kills arrive inside a physics callback, where adding an Area2D is blocked.
	_entities_layer.add_child.call_deferred(gem)
	if is_boss_unit:
		add_screen_shake(12.0)
		_vfx.add_explosion(death_pos, 3.2)
		sfx_requested.emit("explosion")
		boss_state_changed.emit(has_live_boss())
	_emit_hud()


func _on_player_leveled_up(new_level: int) -> void:
	ArenaContent.emit("level_up", {"level": new_level})
	if not _running:
		return
	_pending_level_ups += 1
	_open_next_draft()


## True while the player still owes a pick, so the game must stay paused.
func is_draft_open() -> bool:
	return _draft_open


## Opens one draft at a time. Weapon bonuses come first so they directly follow the level that earned them.
func _open_next_draft() -> void:
	if _draft_open or not _running or not is_instance_valid(player):
		return
	var choices: Array[Dictionary] = []
	while choices.is_empty() and not _pending_masteries.is_empty():
		choices = ArenaWeaponMastery.build_choices(player.get_weapon_slot(_pending_masteries.pop_front() as String), 3)
	if choices.is_empty() and _pending_level_ups > 0:
		_pending_level_ups -= 1
		choices = ArenaUpgradeDraft.build_choices(player, 3)
	if choices.is_empty():
		return
	_draft_open = true
	level_up_choices_ready.emit(choices)


func apply_upgrade_choice(choice: Dictionary) -> void:
	if not is_instance_valid(player):
		return
	_draft_open = false
	var cid := str(choice.get("id", ""))
	match str(choice.get("kind", "")):
		"weapon":
			var w := ArenaContent.get_weapon(cid)
			if w != null:
				player.add_or_upgrade_weapon(w)
				if ArenaWeaponMastery.is_bonus_level(int(player.get_weapon_slot(cid).get("level", 0))):
					_pending_masteries.append(cid)
		"relic":
			var r := ArenaContent.get_relic(cid)
			if r != null:
				player.add_relic(r)
		"perk":
			player.add_weapon_perk(str(choice.get("weapon_id", "")), cid)
	_emit_hud()
	_open_next_draft()


## Called by the wave director when a new phase begins. Reaching one is a snack break: it heals a share of max HP.
func enter_phase(number: int, phase: Dictionary) -> void:
	var tint := ArenaPalette.parse_hex(str(phase.get("tint_hex", "")), Color.WHITE)
	_bg.set_time_of_day(Color.WHITE.lerp(tint, float(phase.get("tint_strength", 0.0))), 4.0)
	if number > 1:
		player.heal(player.get_max_hp() * PHASE_HEAL)
	announced.emit("PHASE %d: %s" % [number, str(phase.get("display_name", "")).to_upper()], str(phase.get("tagline", "")))


func spawn_wave_boss(boss_id: String) -> void:
	var boss := spawn_enemy(boss_id, random_edge_spawn(360.0))
	if boss != null:
		announced.emit("%s!" % boss.def.display_name.to_upper(), "Boss incoming. Mind the feet.")


func _finish_run(victory: bool) -> void:
	if not _running:
		return
	_running = false
	var summary: Dictionary = {
		"victory": victory,
		"elapsed_s": _elapsed_s,
		"kills": _kills,
		"wave": director.wave_index + 1,
		"level": player.level if is_instance_valid(player) else 1,
	}
	ArenaContent.emit("run_end", summary)
	summary["phase_label"] = director.get_phase_label()
	run_finished.emit(summary)


func _emit_hud() -> void:
	if not is_instance_valid(player):
		return
	var weapons_summary: Array[String] = []
	for slot: Dictionary in player.equipped_weapons:
		var wd := slot["def"] as ArenaWeaponDef
		var stars := "★".repeat((slot["perks"] as Array).size())
		weapons_summary.append("%s Lv%d%s" % [wd.display_name, int(slot["level"]), stars])
	hud_state_changed.emit({
		"hp": player.hp,
		"max_hp": player.get_max_hp(),
		"xp": player.xp,
		"xp_to_next": player.xp_to_next,
		"level": player.level,
		"kills": _kills,
		"elapsed_s": _elapsed_s,
		"wave_label": director.get_wave_label(),
		"phase_label": director.get_phase_label(),
		"run_length_s": director.get_run_length_s(),
		"dash_ready": player.get_dash_ready_ratio(),
		"weapons": weapons_summary,
		"relic_count": player.relics.size(),
	})
