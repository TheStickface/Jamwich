class_name ArenaContent
extends RefCounted
## The arena's view of JamRegistry: typed definitions by id, and the events slices can listen to.
## Enemies come from two kinds, "enemy" and "boss"; an id must be unique across both.


static func registry() -> Node:
	return (Engine.get_main_loop() as SceneTree).root.get_node("JamRegistry")


static func ensure_loaded() -> void:
	registry().call("ensure_loaded")


static func _def(kind: String, id: String) -> Dictionary:
	return registry().call("get_def", kind, id) as Dictionary


static func _sorted_ids(kind: String) -> Array[String]:
	var ids: Array[String] = []
	for key: Variant in (registry().call("get_kind", kind) as Dictionary).keys():
		ids.append(str(key))
	ids.sort()
	return ids


static func get_hero(id: String) -> ArenaHeroDef:
	var d := _def("hero", id)
	return null if d.is_empty() else ArenaHeroDef.from_dict(id, d)


static func get_weapon(id: String) -> ArenaWeaponDef:
	var d := _def("weapon", id)
	return null if d.is_empty() else ArenaWeaponDef.from_dict(id, d)


static func get_relic(id: String) -> ArenaRelicDef:
	var d := _def("relic", id)
	return null if d.is_empty() else ArenaRelicDef.from_dict(id, d)


static func get_enemy(id: String) -> ArenaEnemyDef:
	var boss := _def("boss", id)
	if not boss.is_empty():
		return ArenaEnemyDef.from_dict(id, boss, true)
	var d := _def("enemy", id)
	return null if d.is_empty() else ArenaEnemyDef.from_dict(id, d)


static func get_sorted_hero_ids() -> Array[String]:
	return _sorted_ids("hero")


static func get_sorted_weapon_ids() -> Array[String]:
	return _sorted_ids("weapon")


static func get_sorted_relic_ids() -> Array[String]:
	return _sorted_ids("relic")


static func get_slice_ids() -> Array[String]:
	return registry().call("get_slice_ids") as Array[String]


## Enemies no wave names, which is how a slice's enemies join a run: they roam into any wave.
static func get_roaming_enemies() -> Array[String]:
	var named: Dictionary = {}
	for wave: Dictionary in ArenaWaves.waves():
		for spawn: Variant in wave.get("spawns", []) as Array:
			named[str((spawn as Dictionary).get("enemy_id", ""))] = true
	return _sorted_ids("enemy").filter(func(id: String) -> bool: return not named.has(id))


## Bosses no wave names. A wave marked guest_boss brings one of them.
static func get_guest_bosses() -> Array[String]:
	var named: Dictionary = {}
	for wave: Dictionary in ArenaWaves.waves():
		named[str(wave.get("boss_id", ""))] = true
	return _sorted_ids("boss").filter(func(id: String) -> bool: return not named.has(id))


## Tell slices what happened. Payloads hold plain values only, never nodes, so a listener cannot reach the run.
static func emit(event: String, payload: Dictionary) -> void:
	registry().call("emit_event", event, payload)
