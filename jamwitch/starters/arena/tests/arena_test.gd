extends SceneTree
## Gameplay basics of the arena, run by `jamwitch ladder`: definitions are complete, damage lands, a level-up
## offers a draft, and waves advance. It uses whatever content is registered, so new slices do not break it.

## Every definition must state these. The balance check can only judge the numbers a definition states.
const REQUIRED: Dictionary = {
	"hero": ["max_hp", "speed", "pickup_radius"],
	"weapon": ["damage", "cooldown", "projectile_speed", "projectile_count", "pierce", "range_px"],
	"enemy": ["max_hp", "speed", "contact_damage", "xp_value", "radius"],
	"boss": ["max_hp", "speed", "contact_damage", "xp_value", "radius"],
}

var _failed: bool = false


func _check(ok: bool, what: String) -> void:
	if not ok and not _failed:
		_failed = true
		printerr("ARENA_TEST_FAIL: ", what)


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	await process_frame
	var registry := root.get_node("JamRegistry")
	registry.call("ensure_loaded")
	_check_content(registry)

	var main: Node = (load("res://core/main.tscn") as PackedScene).instantiate()
	root.add_child(main)
	await process_frame
	var heroes: Array = (registry.call("get_kind", "hero") as Dictionary).keys()
	heroes.sort()
	main.call("start_run", str(heroes[0]))
	var arena: Node = main.get("arena") as Node
	arena.process_mode = Node.PROCESS_MODE_DISABLED  # the test moves the run along itself
	await process_frame

	_check_damage(registry, arena)
	_check_draft(arena)
	_check_waves(arena)

	main.queue_free()
	await process_frame
	if not _failed:
		print("ARENA_TEST_OK")
	quit(1 if _failed else 0)


func _check_content(registry: Node) -> void:
	for kind: String in REQUIRED:
		var defs: Dictionary = registry.call("get_kind", kind) as Dictionary
		_check(not defs.is_empty(), "nothing registered as " + kind)
		for id: String in defs:
			for field: String in REQUIRED[kind]:
				_check((defs[id] as Dictionary).has(field), "%s '%s' does not state %s" % [kind, id, field])
	for id: String in registry.call("get_kind", "boss") as Dictionary:
		_check((registry.call("get_def", "enemy", id) as Dictionary).is_empty(), "'%s' is both an enemy and a boss" % id)
	var weapons: Dictionary = registry.call("get_kind", "weapon") as Dictionary
	for id: String in registry.call("get_kind", "hero") as Dictionary:
		var start := str((registry.call("get_def", "hero", id) as Dictionary).get("starting_weapon", ""))
		_check(weapons.has(start), "hero '%s' starts with the unknown weapon '%s'" % [id, start])


func _check_damage(registry: Node, arena: Node) -> void:
	var player: Node2D = arena.get("player") as Node2D
	var full := float(player.get("hp"))
	player.call("take_damage", 5.0)
	_check(is_equal_approx(float(player.get("hp")), full - 5.0), "the player did not lose 5 HP")

	var ids: Array = (registry.call("get_kind", "enemy") as Dictionary).keys()
	var enemy: Node2D = arena.call("spawn_enemy", str(ids[0]), Vector2(200.0, 0.0)) as Node2D
	_check(enemy != null, "could not spawn an enemy")
	var hp := float(enemy.get("hp"))
	enemy.call("take_damage", 1.0)
	_check(is_equal_approx(float(enemy.get("hp")), hp - 1.0), "the enemy did not lose 1 HP")
	enemy.call("take_damage", hp)
	_check(int(arena.get("_kills")) == 1, "a killed enemy was not counted")


func _check_draft(arena: Node) -> void:
	var offered: Array = []
	arena.connect("level_up_choices_ready", func(choices: Array[Dictionary]) -> void: offered.assign(choices))
	var player: Node = arena.get("player") as Node
	var level := int(player.get("level"))
	player.call("gain_xp", int(player.get("xp_to_next")))
	_check(int(player.get("level")) == level + 1, "enough XP did not level the player up")
	_check(bool(arena.call("is_draft_open")) and offered.size() > 0, "a level-up offered no choices")
	if offered.size() > 0:
		arena.call("apply_upgrade_choice", offered[0])
	_check(not bool(arena.call("is_draft_open")), "picking a card did not close the draft")


func _check_waves(arena: Node) -> void:
	var director: RefCounted = arena.get("director") as RefCounted
	var waves: Array = director.get("waves") as Array
	var first := float((waves[0] as Dictionary).get("duration_s", 0.0))
	var won := bool(director.call("tick", first + 0.1, arena))
	_check(not won and int(director.get("wave_index")) == 1, "the second wave did not start")
