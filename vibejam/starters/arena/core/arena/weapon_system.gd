class_name ArenaWeaponSystem
extends RefCounted
## Ticks and fires the player's weapon slots, including their mastery bonuses.
## Slot keys: def, level, timer, behavior, perks, plus lazily added shots, pop_t and snack_t.

const POPPER_SPRITE := "nova_spark"

var _delayed: Array[Dictionary] = []  # {t: float, fire: Callable}


func tick(delta: float, player: ArenaPlayer, arena: Node2D, slots: Array[Dictionary]) -> void:
	_tick_delayed(delta)
	var cd_mult := player.get_cooldown_mult()
	var dmg_mult := player.get_damage_mult()
	for slot: Dictionary in slots:
		var def := slot["def"] as ArenaWeaponDef
		var level := int(slot["level"])
		var damage := def.damage * (1.0 + 0.22 * float(level - 1)) * dmg_mult
		var timer := float(slot["timer"]) - delta
		if timer <= 0.0:
			timer = maxf(0.12, def.cooldown * pow(0.92, float(level - 1)) * cd_mult)
			_fire(slot, damage, player, arena)
			_count_encore(slot, damage, timer, player, arena)
		slot["timer"] = timer
		_tick_timed_perks(slot, delta, damage, player, arena)


func on_dash(slots: Array[Dictionary]) -> void:
	for slot: Dictionary in slots:
		if _has(slot, "zoomies"):
			slot["timer"] = 0.0


func _has(slot: Dictionary, perk_id: String) -> bool:
	return (slot["perks"] as Array[String]).has(perk_id)


func _tick_delayed(delta: float) -> void:
	var due: Array[Callable] = []
	var kept: Array[Dictionary] = []
	for item: Dictionary in _delayed:
		item["t"] = float(item["t"]) - delta
		if float(item["t"]) <= 0.0:
			due.append(item["fire"] as Callable)
		else:
			kept.append(item)
	_delayed = kept
	for fire: Callable in due:
		fire.call()


func _count_encore(slot: Dictionary, damage: float, cooldown: float, player: ArenaPlayer, arena: Node2D) -> void:
	if not _has(slot, "encore"):
		return
	var shots := int(slot.get("shots", 0)) + 1
	if shots >= int(ArenaWeaponMastery.get_value("encore", "every_shots")):
		shots = 0
		_delayed.append({"t": cooldown * 0.5, "fire": _fire.bind(slot, damage, player, arena)})
	slot["shots"] = shots


func _tick_timed_perks(slot: Dictionary, delta: float, damage: float, player: ArenaPlayer, arena: Node2D) -> void:
	if _has(slot, "party_popper") and _timer_due(slot, "pop_t", "party_popper", delta):
		var radius := ArenaWeaponMastery.get_value("party_popper", "radius")
		arena.call("spawn_nova", player.global_position, radius, damage, ArenaPalette.hero_accent(), POPPER_SPRITE)
		player.weapon_fired.emit("nova")
	if _has(slot, "snack_break") and _timer_due(slot, "snack_t", "snack_break", delta) and player.hp < player.get_max_hp():
		player.heal(ArenaWeaponMastery.get_value("snack_break", "heal"))
		arena.call("spawn_floating_text", player.global_position + Vector2(-14.0, -38.0), "nom", ArenaPalette.ground().lightened(0.45))


func _timer_due(slot: Dictionary, key: String, perk_id: String, delta: float) -> bool:
	var period := ArenaWeaponMastery.get_value(perk_id, "every_s")
	var t := float(slot.get(key, 0.0)) + delta
	slot[key] = fmod(t, period)
	return t >= period


## The weapon's stats after bonuses. Custom behaviors receive this copy, so "any" bonuses reach them too.
func _effective_def(slot: Dictionary) -> ArenaWeaponDef:
	var def := slot["def"] as ArenaWeaponDef
	if not _has(slot, "jumbo"):
		return def
	if not slot.has("jumbo_def"):
		var jumbo := def.duplicate() as ArenaWeaponDef
		jumbo.range_px *= ArenaWeaponMastery.get_value("jumbo", "range_mult")
		jumbo.pierce += int(ArenaWeaponMastery.get_value("jumbo", "pierce_add"))
		slot["jumbo_def"] = jumbo
	return slot["jumbo_def"] as ArenaWeaponDef


func _hit_mods(slot: Dictionary) -> Dictionary:
	var mods: Dictionary = {}
	if _has(slot, "brain_freeze"):
		mods["chill_s"] = ArenaWeaponMastery.get_value("brain_freeze", "chill_s")
	if _has(slot, "boing"):
		mods["bounces"] = int(ArenaWeaponMastery.get_value("boing", "bounces"))
	if _has(slot, "confetti"):
		mods["shards"] = int(ArenaWeaponMastery.get_value("confetti", "shards"))
		mods["shard_damage"] = ArenaWeaponMastery.get_value("confetti", "shard_damage")
	if _has(slot, "tidy_up"):
		mods["tidy"] = true
	return mods


func _fire(slot: Dictionary, damage: float, player: ArenaPlayer, arena: Node2D) -> void:
	var def := _effective_def(slot)
	match def.attack_kind:
		"nova":
			_fire_nova(slot, def, damage, player, arena)
			player.weapon_fired.emit("nova")
		"custom":
			var behavior: Variant = slot.get("behavior", null)
			if behavior is ArenaWeaponBehavior:
				(behavior as ArenaWeaponBehavior).fire(arena, player, def, damage)
			player.weapon_fired.emit("custom")
		_:
			_fire_projectiles(slot, def, damage, player, arena)
			player.weapon_fired.emit("projectile")


func _fire_nova(slot: Dictionary, def: ArenaWeaponDef, damage: float, player: ArenaPlayer, arena: Node2D) -> void:
	var radius := def.range_px * (1.0 + 0.1 * float(int(slot["level"]) - 1))
	var color := ArenaPalette.parse_hex(def.color_hex, ArenaPalette.conductor())
	var mods := _hit_mods(slot)
	arena.call("spawn_nova", player.global_position, radius, damage, color, def.sprite_id, mods)
	if _has(slot, "aftershock"):
		var wide := radius * ArenaWeaponMastery.get_value("aftershock", "radius_mult")
		var soft := damage * ArenaWeaponMastery.get_value("aftershock", "damage_mult")
		_delayed.append({
			"t": ArenaWeaponMastery.get_value("aftershock", "delay_s"),
			"fire": func() -> void: arena.call("spawn_nova", player.global_position, wide, soft, color, def.sprite_id, mods),
		})


func _fire_projectiles(slot: Dictionary, def: ArenaWeaponDef, damage: float, player: ArenaPlayer, arena: Node2D) -> void:
	var nearest: ArenaEnemy = arena.call("get_nearest_enemy", player.global_position, def.range_px) as ArenaEnemy
	var base_dir := player.last_move_dir
	if nearest != null:
		base_dir = (nearest.global_position - player.global_position).normalized()
	var count := def.projectile_count + int((int(slot["level"]) - 1) / 2)
	var spread_rad := deg_to_rad(def.spread_deg)
	var dirs: Array[Vector2] = []
	for i: int in range(count):
		var angle := 0.0
		if count > 1:
			angle = lerpf(-spread_rad * 0.5, spread_rad * 0.5, float(i) / float(count - 1))
		dirs.append(base_dir.rotated(angle))
	if _has(slot, "rear_view"):
		dirs.append(-base_dir)
	var color := ArenaPalette.parse_hex(def.color_hex, ArenaPalette.water_light())
	var mods := _hit_mods(slot)
	for dir: Vector2 in dirs:
		arena.call("spawn_projectile", player.global_position, dir, def.projectile_speed, damage, def.pierce, color, def.range_px, 0.0, def.sprite_id, mods)
