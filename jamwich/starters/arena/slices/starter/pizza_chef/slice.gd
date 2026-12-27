extends JamSlice
## Example arena slice: a hero, a weapon with its own behaviour, a relic and an enemy.
## Copy this folder to @@SLICES@@/<your handle>/<your idea>/ and change the ids to make your own.


func register(registry: Node) -> void:
	# The behaviour script sits next to this file, wherever the folder is copied to.
	var folder: String = (get_script() as Script).resource_path.get_base_dir()

	registry.call("add", "hero", "pizza_chef", {
		"display_name": "Pizza Chef",
		"description": "Starts with the returning Boomerang Pizza.",
		"max_hp": 95,
		"speed": 270,
		"pickup_radius": 105,
		"starting_weapon": "boomerang_pizza",
		"color_hex": "#FD9F07",
		"hat_style": "crown",
		"sprite_id": "egg_boy",
	})
	registry.call("add", "weapon", "boomerang_pizza", {
		"display_name": "Boomerang Pizza",
		"description": "Flings a spinning slice that comes back through foes.",
		"damage": 20,
		"cooldown": 0.9,
		"projectile_speed": 520,
		"projectile_count": 1,
		"spread_deg": 0,
		"pierce": 5,
		"range_px": 340,
		"color_hex": "#FD9F07",
		"attack_kind": "custom",
		"behavior_script_path": folder.path_join("boomerang_behavior.gd"),
		"sprite_id": "shuriken",
		"icon_id": "dish",
	})
	registry.call("add", "relic", "hot_sauce", {
		"display_name": "Extra Hot Sauce",
		"description": "+25% Weapon Damage and +10% Move Speed.",
		"stat_modifiers": {"damage_mult": 0.25, "speed_mult": 0.1},
		"color_hex": "#FD9F07",
		"icon_id": "potion",
	})
	# No wave names this enemy, so it roams into any wave.
	registry.call("add", "enemy", "gremlin", {
		"display_name": "Chaos Gremlin",
		"max_hp": 26,
		"speed": 150,
		"contact_damage": 7,
		"xp_value": 14,
		"radius": 14,
		"color_hex": "#FD9F07",
		"shape": "diamond",
		"sprite_id": "axolot",
	})
