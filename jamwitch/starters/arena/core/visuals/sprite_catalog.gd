class_name ArenaSprites
extends RefCounted
## The CC0 Ninja Adventure sprites a definition can name in sprite_id or icon_id.
## Literal preload() paths only, so exports and the PR gates stay clean.

const HEROES: Dictionary = {
	"boy": {
		"walk": preload("res://assets/ninja_adventure/heroes/boy/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/boy/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/boy/face.png"),
	},
	"ninja_green": {
		"walk": preload("res://assets/ninja_adventure/heroes/ninja_green/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/ninja_green/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/ninja_green/face.png"),
	},
	"egg_boy": {
		"walk": preload("res://assets/ninja_adventure/heroes/egg_boy/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/egg_boy/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/egg_boy/face.png"),
	},
	"knight": {
		"walk": preload("res://assets/ninja_adventure/heroes/knight/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/knight/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/knight/face.png"),
	},
	"samurai": {
		"walk": preload("res://assets/ninja_adventure/heroes/samurai/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/samurai/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/samurai/face.png"),
	},
	"ninja_blue": {
		"walk": preload("res://assets/ninja_adventure/heroes/ninja_blue/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/ninja_blue/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/ninja_blue/face.png"),
	},
	"monk": {
		"walk": preload("res://assets/ninja_adventure/heroes/monk/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/monk/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/monk/face.png"),
	},
	"princess": {
		"walk": preload("res://assets/ninja_adventure/heroes/princess/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/princess/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/princess/face.png"),
	},
	"skeleton": {
		"walk": preload("res://assets/ninja_adventure/heroes/skeleton/walk.png"),
		"idle": preload("res://assets/ninja_adventure/heroes/skeleton/idle.png"),
		"face": preload("res://assets/ninja_adventure/heroes/skeleton/face.png"),
	},
}

const ENEMIES: Dictionary = {
	"slime": preload("res://assets/ninja_adventure/enemies/slime.png"),
	"blue_bat": preload("res://assets/ninja_adventure/enemies/blue_bat.png"),
	"cyclope": preload("res://assets/ninja_adventure/enemies/cyclope.png"),
	"axolot": preload("res://assets/ninja_adventure/enemies/axolot.png"),
	"bamboo": preload("res://assets/ninja_adventure/enemies/bamboo.png"),
	"dragon": preload("res://assets/ninja_adventure/enemies/dragon.png"),
	"kappa_green": preload("res://assets/ninja_adventure/enemies/kappa_green.png"),
	"flam": preload("res://assets/ninja_adventure/enemies/flam.png"),
	"skull_blue": preload("res://assets/ninja_adventure/enemies/skull_blue.png"),
	"bear": preload("res://assets/ninja_adventure/enemies/bear.png"),
}

const BOSSES: Dictionary = {
	"giant_racoon_gold": {
		"tex": preload("res://assets/ninja_adventure/bosses/giant_racoon_gold/idle.png"),
		"frames": 6,
		"frame_w": 60,
		"frame_h": 60,
		"face": preload("res://assets/ninja_adventure/bosses/giant_racoon_gold/face.png"),
	},
	"demon_cyclop": {
		"tex": preload("res://assets/ninja_adventure/bosses/demon_cyclop/walk.png"),
		"frames": 6,
		"frame_w": 50,
		"frame_h": 50,
		"face": preload("res://assets/ninja_adventure/bosses/demon_cyclop/face.png"),
	},
	"giant_slime": {
		"tex": preload("res://assets/ninja_adventure/bosses/giant_slime/idle.png"),
		"frames": 5,
		"frame_w": 62,
		"frame_h": 52,
		"face": preload("res://assets/ninja_adventure/bosses/giant_slime/face.png"),
	},
}

const PROJECTILES: Dictionary = {
	"energy_ball": {
		"tex": preload("res://assets/ninja_adventure/fx/energy_ball.png"),
		"frames": 4,
		"frame_w": 16,
		"frame_h": 16,
		"spin": false,
	},
	"fireball": {
		"tex": preload("res://assets/ninja_adventure/fx/fireball.png"),
		"frames": 4,
		"frame_w": 16,
		"frame_h": 16,
		"spin": false,
	},
	"shuriken": {
		"tex": preload("res://assets/ninja_adventure/fx/shuriken.png"),
		"frames": 2,
		"frame_w": 16,
		"frame_h": 16,
		"spin": true,
	},
	"big_shuriken": {
		"tex": preload("res://assets/ninja_adventure/fx/big_shuriken.png"),
		"frames": 2,
		"frame_w": 23,
		"frame_h": 23,
		"spin": true,
	},
	"kunai": {
		"tex": preload("res://assets/ninja_adventure/fx/kunai.png"),
		"frames": 1,
		"frame_w": 14,
		"frame_h": 5,
		"spin": false,
	},
	"arrow": {
		"tex": preload("res://assets/ninja_adventure/fx/arrow.png"),
		"frames": 1,
		"frame_w": 13,
		"frame_h": 5,
		"spin": false,
	},
}

const NOVAS: Dictionary = {
	"nova_orange": {
		"tex": preload("res://assets/ninja_adventure/fx/nova_orange.png"),
		"frames": 4,
		"frame_w": 32,
		"frame_h": 32,
	},
	"nova_spark": {
		"tex": preload("res://assets/ninja_adventure/fx/nova_spark.png"),
		"frames": 6,
		"frame_w": 32,
		"frame_h": 32,
	},
}

const ICONS: Dictionary = {
	"shuriken": preload("res://assets/ninja_adventure/icons/shuriken.png"),
	"kunai": preload("res://assets/ninja_adventure/icons/kunai.png"),
	"arrow": preload("res://assets/ninja_adventure/icons/arrow.png"),
	"book_thunder": preload("res://assets/ninja_adventure/icons/book_thunder.png"),
	"book_fire": preload("res://assets/ninja_adventure/icons/book_fire.png"),
	"book_ice": preload("res://assets/ninja_adventure/icons/book_ice.png"),
	"dish": preload("res://assets/ninja_adventure/icons/dish.png"),
	"boot": preload("res://assets/ninja_adventure/icons/boot.png"),
	"scroll": preload("res://assets/ninja_adventure/icons/scroll.png"),
	"amulet": preload("res://assets/ninja_adventure/icons/amulet.png"),
	"attack_upgrade": preload("res://assets/ninja_adventure/icons/attack_upgrade.png"),
	"potion": preload("res://assets/ninja_adventure/icons/potion.png"),
	"heart": preload("res://assets/ninja_adventure/icons/heart.png"),
}

const GEMS: Dictionary = {
	"normal": preload("res://assets/ninja_adventure/pickups/gem_green.png"),
	"boss": preload("res://assets/ninja_adventure/pickups/gem_yellow.png"),
}

const EXPLOSION: Dictionary = {
	"tex": preload("res://assets/ninja_adventure/fx/explosion.png"),
	"frames": 9,
	"frame_w": 40,
	"frame_h": 40,
}

const SHADOW: Texture2D = preload("res://assets/ninja_adventure/fx/shadow.png")
const TILESET_FIELD: Texture2D = preload("res://assets/ninja_adventure/tiles/tileset_field.png")


static func has_hero(id: String) -> bool:
	return not id.is_empty() and HEROES.has(id)


static func get_hero(id: String) -> Dictionary:
	return HEROES.get(id, {}) as Dictionary


static func has_enemy(id: String) -> bool:
	return not id.is_empty() and ENEMIES.has(id)


static func get_enemy_sheet(id: String) -> Texture2D:
	return ENEMIES.get(id, null) as Texture2D


static func has_boss(id: String) -> bool:
	return not id.is_empty() and BOSSES.has(id)


static func get_boss(id: String) -> Dictionary:
	return BOSSES.get(id, {}) as Dictionary


static func has_projectile(id: String) -> bool:
	return not id.is_empty() and PROJECTILES.has(id)


static func get_projectile(id: String) -> Dictionary:
	return PROJECTILES.get(id, {}) as Dictionary


static func get_nova(id: String) -> Dictionary:
	return NOVAS.get(id, {}) as Dictionary


static func get_icon(id: String) -> Texture2D:
	return ICONS.get(id, null) as Texture2D


static func get_gem(is_boss: bool) -> Texture2D:
	return GEMS.get("boss" if is_boss else "normal", null) as Texture2D


static func get_explosion() -> Dictionary:
	return EXPLOSION


static func get_shadow() -> Texture2D:
	return SHADOW


static func get_tileset_field() -> Texture2D:
	return TILESET_FIELD
