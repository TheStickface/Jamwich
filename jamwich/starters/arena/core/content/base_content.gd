extends JamSlice
## The arena's own heroes, weapons, relics, enemies and bosses. JamRegistry loads this before any slice,
## with author "core", so a slice that reuses one of these ids is reported as a duplicate.


func register(registry: Node) -> void:
	_heroes(registry)
	_weapons(registry)
	_relics(registry)
	_enemies(registry)
	_bosses(registry)


func _heroes(registry: Node) -> void:
	registry.call("add", "hero", "ranger", {
		"display_name": "Meadow Ranger",
		"description": "Balanced survivor armed with the Pulse Blaster.",
		"max_hp": 100,
		"speed": 255,
		"pickup_radius": 95,
		"starting_weapon": "pulse_blaster",
		"color_hex": "#50B7BA",
		"hat_style": "beanie",
		"sprite_id": "boy",
	})
	registry.call("add", "hero", "scout", {
		"display_name": "Meadow Scout",
		"description": "Fast skirmisher packing a close-range Scatter Shot.",
		"max_hp": 85,
		"speed": 295,
		"pickup_radius": 105,
		"starting_weapon": "scatter_shot",
		"color_hex": "#FD9F07",
		"hat_style": "antenna",
		"sprite_id": "ninja_green",
	})


func _weapons(registry: Node) -> void:
	registry.call("add", "weapon", "pulse_blaster", {
		"display_name": "Pulse Blaster",
		"description": "Fires a steady turquoise bolt at the nearest threat.",
		"damage": 18,
		"cooldown": 0.55,
		"projectile_speed": 620,
		"projectile_count": 1,
		"spread_deg": 0,
		"pierce": 1,
		"range_px": 560,
		"color_hex": "#50B7BA",
		"attack_kind": "projectile",
		"sprite_id": "energy_ball",
		"icon_id": "book_ice",
	})
	registry.call("add", "weapon", "scatter_shot", {
		"display_name": "Scatter Shot",
		"description": "Blasts a 3-pellet amber fan in front of you.",
		"damage": 11,
		"cooldown": 0.85,
		"projectile_speed": 560,
		"projectile_count": 3,
		"spread_deg": 24,
		"pierce": 1,
		"range_px": 380,
		"color_hex": "#FD9F07",
		"attack_kind": "projectile",
		"sprite_id": "fireball",
		"icon_id": "book_fire",
	})
	registry.call("add", "weapon", "shock_ring", {
		"display_name": "Shock Ring",
		"description": "Emits a brass radial pulse that damages nearby enemies.",
		"damage": 24,
		"cooldown": 1.8,
		"projectile_speed": 0,
		"projectile_count": 1,
		"spread_deg": 0,
		"pierce": 99,
		"range_px": 175,
		"color_hex": "#DDAC3F",
		"attack_kind": "nova",
		"sprite_id": "nova_orange",
		"icon_id": "book_thunder",
	})


func _relics(registry: Node) -> void:
	registry.call("add", "relic", "titan_heart", {
		"display_name": "Titan Heart",
		"description": "+25 Max HP and heal +25 immediately.",
		"stat_modifiers": {"max_hp": 25, "heal": 25},
		"color_hex": "#50B7BA",
		"icon_id": "heart",
	})
	registry.call("add", "relic", "swift_boots", {
		"display_name": "Swift Boots",
		"description": "+12% Move Speed.",
		"stat_modifiers": {"speed_mult": 0.12},
		"color_hex": "#FD9F07",
		"icon_id": "boot",
	})
	registry.call("add", "relic", "overclock_coil", {
		"display_name": "Overclock Coil",
		"description": "12% faster weapon cooldowns.",
		"stat_modifiers": {"cooldown_mult": -0.12},
		"color_hex": "#DDAC3F",
		"icon_id": "scroll",
	})
	registry.call("add", "relic", "magnet_core", {
		"display_name": "Magnet Core",
		"description": "+60 XP pickup radius.",
		"stat_modifiers": {"pickup_radius": 60},
		"color_hex": "#156B7F",
		"icon_id": "amulet",
	})
	registry.call("add", "relic", "heavy_rounds", {
		"display_name": "Heavy Rounds",
		"description": "+20% Weapon Damage.",
		"stat_modifiers": {"damage_mult": 0.2},
		"color_hex": "#B4A58F",
		"icon_id": "attack_upgrade",
	})


func _enemies(registry: Node) -> void:
	registry.call("add", "enemy", "slime_grunt", {
		"display_name": "Meadow Slime",
		"max_hp": 30,
		"speed": 95,
		"contact_damage": 8,
		"xp_value": 10,
		"radius": 16,
		"color_hex": "#47854A",
		"shape": "circle",
		"sprite_id": "slime",
	})
	registry.call("add", "enemy", "dart_mite", {
		"display_name": "Dart Mite",
		"max_hp": 18,
		"speed": 175,
		"contact_damage": 6,
		"xp_value": 12,
		"radius": 12,
		"color_hex": "#FD9F07",
		"shape": "diamond",
		"sprite_id": "blue_bat",
	})
	registry.call("add", "enemy", "brute_golem", {
		"display_name": "Stucco Brute",
		"max_hp": 110,
		"speed": 62,
		"contact_damage": 16,
		"xp_value": 28,
		"radius": 26,
		"color_hex": "#B4A58F",
		"shape": "square",
		"sprite_id": "cyclope",
	})
	registry.call("add", "enemy", "bamboo_bouncer", {
		"display_name": "Bamboo Bouncer",
		"max_hp": 64,
		"speed": 84,
		"contact_damage": 11,
		"xp_value": 20,
		"radius": 20,
		"color_hex": "#47854A",
		"shape": "square",
		"sprite_id": "bamboo",
	})
	registry.call("add", "enemy", "boo_hoo", {
		"display_name": "Boo Hoo",
		"max_hp": 44,
		"speed": 140,
		"contact_damage": 10,
		"xp_value": 18,
		"radius": 15,
		"color_hex": "#50B7BA",
		"shape": "circle",
		"sprite_id": "skull_blue",
	})
	registry.call("add", "enemy", "hot_take", {
		"display_name": "Hot Take",
		"max_hp": 32,
		"speed": 178,
		"contact_damage": 13,
		"xp_value": 17,
		"radius": 14,
		"color_hex": "#FD9F07",
		"shape": "diamond",
		"sprite_id": "flam",
	})
	registry.call("add", "enemy", "unbearable_bear", {
		"display_name": "Unbearable Bear",
		"max_hp": 170,
		"speed": 74,
		"contact_damage": 20,
		"xp_value": 36,
		"radius": 28,
		"color_hex": "#B4A58F",
		"shape": "square",
		"sprite_id": "bear",
	})
	registry.call("add", "enemy", "smol_dragon", {
		"display_name": "Smol Dragon",
		"max_hp": 95,
		"speed": 128,
		"contact_damage": 17,
		"xp_value": 32,
		"radius": 20,
		"color_hex": "#DDAC3F",
		"shape": "hex",
		"sprite_id": "dragon",
	})


func _bosses(registry: Node) -> void:
	registry.call("add", "boss", "boss_overlord", {
		"display_name": "Brass Overlord",
		"max_hp": 2200,
		"speed": 82,
		"contact_damage": 24,
		"xp_value": 250,
		"radius": 42,
		"color_hex": "#DDAC3F",
		"shape": "hex",
		"sprite_id": "giant_racoon_gold",
	})
	registry.call("add", "boss", "sir_wobbles", {
		"display_name": "Sir Wobbles",
		"max_hp": 900,
		"speed": 72,
		"contact_damage": 18,
		"xp_value": 150,
		"radius": 44,
		"color_hex": "#47854A",
		"shape": "circle",
		"sprite_id": "giant_slime",
	})
	registry.call("add", "boss", "cyclops_dad", {
		"display_name": "Disappointed Cyclops Dad",
		"max_hp": 1300,
		"speed": 80,
		"contact_damage": 22,
		"xp_value": 200,
		"radius": 46,
		"color_hex": "#156B7F",
		"shape": "hex",
		"sprite_id": "demon_cyclop",
	})
