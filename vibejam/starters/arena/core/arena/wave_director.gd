class_name ArenaWaveDirector
extends RefCounted
## Run pacing: phases, timed waves, bosses and weighted pack spawning.

const MAX_LIVE_ENEMIES := 110

var wave_index: int = 0
var wave_timer_s: float = 0.0
var spawn_timer_s: float = 0.35

var waves: Array[Dictionary] = ArenaWaves.waves()


func reset() -> void:
	wave_index = 0
	wave_timer_s = 0.0
	spawn_timer_s = 0.35


func start(arena: JamArena) -> void:
	_begin_wave(arena, true)


## Returns true when the run is won: the last wave timed out and no boss is left.
func tick(delta: float, arena: JamArena) -> bool:
	if waves.is_empty():
		return false
	var wave := _get_wave()
	wave_timer_s += delta
	spawn_timer_s -= delta
	if spawn_timer_s <= 0.0:
		spawn_timer_s = maxf(0.25, float(wave.get("spawn_interval_s", 1.0)))
		_spawn_pack(wave, arena)

	if wave_timer_s >= float(wave.get("duration_s", 25.0)):
		if wave_index < waves.size() - 1:
			var old_phase := str(wave.get("phase", ""))
			wave_index += 1
			wave_timer_s = 0.0
			_begin_wave(arena, str(_get_wave().get("phase", "")) != old_phase)
		elif not arena.has_live_boss():
			return true
	return false


func _begin_wave(arena: JamArena, new_phase: bool) -> void:
	if new_phase:
		arena.enter_phase(get_phase_number(), get_phase())
	var boss_id := str(_get_wave().get("boss_id", ""))
	if bool(_get_wave().get("guest_boss", false)):
		var guests := ArenaContent.get_guest_bosses()
		if not guests.is_empty():
			boss_id = guests[randi() % guests.size()]
	if not boss_id.is_empty():
		arena.spawn_wave_boss(boss_id)
	ArenaContent.emit("wave_start", {"wave": wave_index + 1, "phase": str(_get_wave().get("phase", "")), "boss_id": boss_id})


func _get_wave() -> Dictionary:
	if waves.is_empty():
		return {}
	return waves[mini(wave_index, waves.size() - 1)]


func get_phase() -> Dictionary:
	return ArenaWaves.PHASES.get(str(_get_wave().get("phase", "")), {}) as Dictionary


## 1-based count of distinct phases reached so far.
func get_phase_number() -> int:
	var seen: Dictionary = {}
	for i: int in range(mini(wave_index + 1, waves.size())):
		seen[str(waves[i].get("phase", ""))] = true
	return maxi(1, seen.size())


func get_enemy_hp_mult() -> float:
	return float(get_phase().get("enemy_hp_mult", 1.0))


func get_run_length_s() -> float:
	var total := 0.0
	for wave: Dictionary in waves:
		total += float(wave.get("duration_s", 25.0))
	return total


func get_wave_label() -> String:
	return "W%d: %s" % [wave_index + 1, str(_get_wave().get("display_name", "Wave"))]


func get_phase_label() -> String:
	return "Phase %d: %s" % [get_phase_number(), str(get_phase().get("display_name", "Meadow"))]


func _spawn_pack(wave: Dictionary, arena: JamArena) -> void:
	if arena.get_enemies().size() >= MAX_LIVE_ENEMIES:
		return
	var extra_chance := float(wave.get("extra_enemy_chance", 0.0))
	var extra_ids := ArenaContent.get_roaming_enemies()
	if not extra_ids.is_empty() and randf() < extra_chance:
		_spawn_one(extra_ids[randi() % extra_ids.size()], arena, 340.0)
		return

	var spawns_raw: Variant = wave.get("spawns", [])
	if not (spawns_raw is Array) or (spawns_raw as Array).is_empty():
		return
	var spawns := spawns_raw as Array
	var total_weight := 0.0
	for entry_v: Variant in spawns:
		if entry_v is Dictionary:
			total_weight += float((entry_v as Dictionary).get("weight", 1.0))
	var pick := randf() * maxf(0.01, total_weight)
	var chosen: Dictionary = spawns[0] as Dictionary
	var acc := 0.0
	for entry_v: Variant in spawns:
		if entry_v is Dictionary:
			var d := entry_v as Dictionary
			acc += float(d.get("weight", 1.0))
			if pick <= acc:
				chosen = d
				break
	var enemy_id := str(chosen.get("enemy_id", "slime_grunt"))
	var count := maxi(1, int(chosen.get("count", 1)))
	for _i: int in range(count):
		_spawn_one(enemy_id, arena, 350.0)


func _spawn_one(enemy_id: String, arena: JamArena, min_dist: float) -> void:
	var fancy := randf() < float(get_phase().get("fancy_chance", 0.0))
	arena.spawn_enemy(enemy_id, arena.random_edge_spawn(min_dist), fancy)
