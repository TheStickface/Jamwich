class_name ArenaWeaponBehavior
extends Node2D
## Base class for a slice's custom weapon (attack_kind "custom"). The script lives in the slice folder
## and the weapon names it in behavior_script_path. It may call the arena's public functions, such as
## get_nearest_enemy, get_enemies, spawn_projectile and spawn_nova.


## Called each time the weapon's cooldown ends. `damage` already includes level and relic bonuses.
func fire(_arena: Node2D, _player: Node2D, _def: ArenaWeaponDef, _damage: float) -> void:
	pass
