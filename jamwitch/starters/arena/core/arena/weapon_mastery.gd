class_name ArenaWeaponMastery
extends RefCounted
## Catalog of weapon bonuses. Reaching a BONUS_LEVELS level offers a pick of three.
## "any" bonuses work on every weapon, including custom slice weapons, with no slice changes.
## Fields besides the card text are the tuning values read by ArenaWeaponSystem.

const BONUS_LEVELS: Array[int] = [3, 6]

const PERKS: Dictionary = {
	"encore": {
		"display_name": "Encore!",
		"description": "Every 3rd attack takes a bow and fires again for free.",
		"kinds": ["any"], "icon_id": "scroll", "every_shots": 3,
	},
	"jumbo": {
		"display_name": "Jumbo Size",
		"description": "+30% reach and +1 pierce. Would you like fries with that?",
		"kinds": ["any"], "icon_id": "attack_upgrade", "range_mult": 1.3, "pierce_add": 1,
	},
	"zoomies": {
		"display_name": "Zoomies",
		"description": "Dashing instantly reloads this weapon.",
		"kinds": ["any"], "icon_id": "boot",
	},
	"party_popper": {
		"display_name": "Party Popper",
		"description": "Every 3 seconds, surprise! A ring around you hits for this weapon's damage.",
		"kinds": ["any"], "icon_id": "potion", "every_s": 3.0, "radius": 135.0,
	},
	"snack_break": {
		"display_name": "Snack Break",
		"description": "Heals 2 HP every 6 seconds. Chew quietly.",
		"kinds": ["any"], "icon_id": "heart", "every_s": 6.0, "heal": 2.0,
	},
	"boing": {
		"display_name": "Boing!",
		"description": "Spent shots bounce to one more enemy nearby.",
		"kinds": ["projectile"], "icon_id": "shuriken", "bounces": 1,
	},
	"confetti": {
		"display_name": "Confetti Shot",
		"description": "The first hit bursts into 3 shards for 35% damage each.",
		"kinds": ["projectile"], "icon_id": "book_fire", "shards": 3, "shard_damage": 0.35,
	},
	"rear_view": {
		"display_name": "Eyes in the Back",
		"description": "Also fires one shot behind you. No peeking.",
		"kinds": ["projectile"], "icon_id": "arrow",
	},
	"brain_freeze": {
		"display_name": "Brain Freeze",
		"description": "Hits slow enemies by 45% for 1.5 seconds. Bosses barely notice.",
		"kinds": ["projectile", "nova"], "icon_id": "book_ice", "chill_s": 1.5,
	},
	"aftershock": {
		"display_name": "Aftershock",
		"description": "A second, 40% wider ring follows for half damage.",
		"kinds": ["nova"], "icon_id": "book_thunder", "delay_s": 0.35, "radius_mult": 1.4, "damage_mult": 0.5,
	},
	"tidy_up": {
		"display_name": "Tidy Up",
		"description": "Rings also vacuum up every XP gem they touch.",
		"kinds": ["nova"], "icon_id": "amulet",
	},
}


static func is_bonus_level(level: int) -> bool:
	return BONUS_LEVELS.has(level)


static func get_value(perk_id: String, key: String) -> float:
	return float((PERKS[perk_id] as Dictionary)[key])


## Up to `count` random bonuses this weapon can use and does not have yet, as draft cards.
static func build_choices(slot: Dictionary, count: int) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	if slot.is_empty():
		return out
	var def := slot["def"] as ArenaWeaponDef
	var owned := slot["perks"] as Array[String]
	for perk_id: String in PERKS:
		var perk := PERKS[perk_id] as Dictionary
		var kinds := perk["kinds"] as Array
		if owned.has(perk_id) or not (kinds.has("any") or kinds.has(def.attack_kind)):
			continue
		out.append({
			"kind": "perk",
			"id": perk_id,
			"weapon_id": def.id,
			"weapon_name": def.display_name,
			"weapon_level": int(slot["level"]),
			"title": perk["display_name"],
			"tag": "BONUS",
			"author": "core",
			"description": perk["description"],
			"color_hex": def.color_hex,
			"icon_id": perk["icon_id"],
		})
	out.shuffle()
	return out.slice(0, count)
