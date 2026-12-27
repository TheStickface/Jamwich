extends ArenaWeaponBehavior
## Custom weapon behaviour: throws a spinning boomerang that returns to the player.


func fire(arena: Node2D, player: Node2D, def: ArenaWeaponDef, damage: float) -> void:
	var target: Node2D = arena.call("get_nearest_enemy", player.global_position, def.range_px) as Node2D
	var dir: Vector2 = player.get("last_move_dir") as Vector2
	if target != null:
		dir = (target.global_position - player.global_position).normalized()
	var color := ArenaPalette.parse_hex(def.color_hex, ArenaPalette.hero_accent())
	arena.call("spawn_projectile", player.global_position, dir, def.projectile_speed, damage, def.pierce, color,
		def.range_px, 0.34, def.sprite_id)
