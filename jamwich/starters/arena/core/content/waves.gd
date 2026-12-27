class_name ArenaWaves
extends RefCounted
## The run: ten one-minute waves in five phases. Owned by core, so slices do not register these.
## A wave's extra_enemy_chance is the share of packs replaced by an enemy no wave names (a slice's enemy).
## A guest_boss wave brings a boss no wave names, when a slice registered one.

const PHASES: Dictionary = {
	"picnic": {
		"display_name": "Picnic Weather",
		"tagline": "Lovely day. Shame about the slimes.",
		"tint_hex": "#47854A",
		"tint_strength": 0,
		"enemy_hp_mult": 1.0,
		"fancy_chance": 0,
	},
	"golden_hour": {
		"display_name": "Golden Hour",
		"tagline": "Everything looks nicer. Everything still bites.",
		"tint_hex": "#FD9F07",
		"tint_strength": 0.4,
		"enemy_hp_mult": 1.3,
		"fancy_chance": 0.05,
	},
	"spooky_dusk": {
		"display_name": "Spooky Dusk",
		"tagline": "The ghosts are shy. The fire is not.",
		"tint_hex": "#156B7F",
		"tint_strength": 0.45,
		"enemy_hp_mult": 1.6,
		"fancy_chance": 0.08,
	},
	"gremlin_oclock": {
		"display_name": "Gremlin o'Clock",
		"tagline": "Nobody should be awake right now.",
		"tint_hex": "#156B7F",
		"tint_strength": 0.75,
		"enemy_hp_mult": 2.0,
		"fancy_chance": 0.11,
	},
	"brass_dawn": {
		"display_name": "Brass Dawn",
		"tagline": "The Overlord has had his coffee.",
		"tint_hex": "#DDAC3F",
		"tint_strength": 0.55,
		"enemy_hp_mult": 2.6,
		"fancy_chance": 0.14,
	},
}

const WAVES: Array[Dictionary] = [
	{
		"display_name": "Warmup Meadow",
		"phase": "picnic",
		"duration_s": 60,
		"spawn_interval_s": 1.15,
		"extra_enemy_chance": 0.15,
		"spawns": [
			{"enemy_id": "slime_grunt", "weight": 1.0, "count": 2},
		],
	},
	{
		"display_name": "Dart Swarm",
		"phase": "picnic",
		"duration_s": 60,
		"spawn_interval_s": 1.0,
		"extra_enemy_chance": 0.2,
		"spawns": [
			{"enemy_id": "slime_grunt", "weight": 0.65, "count": 2},
			{"enemy_id": "dart_mite", "weight": 0.35, "count": 3},
		],
	},
	{
		"display_name": "Bamboo Bounce",
		"phase": "golden_hour",
		"duration_s": 60,
		"spawn_interval_s": 1.0,
		"extra_enemy_chance": 0.2,
		"spawns": [
			{"enemy_id": "slime_grunt", "weight": 0.4, "count": 4},
			{"enemy_id": "dart_mite", "weight": 0.25, "count": 4},
			{"enemy_id": "bamboo_bouncer", "weight": 0.35, "count": 3},
		],
	},
	{
		"display_name": "Wobble Warning",
		"phase": "golden_hour",
		"duration_s": 60,
		"spawn_interval_s": 1.05,
		"boss_id": "sir_wobbles",
		"extra_enemy_chance": 0.2,
		"spawns": [
			{"enemy_id": "slime_grunt", "weight": 0.5, "count": 5},
			{"enemy_id": "bamboo_bouncer", "weight": 0.35, "count": 3},
			{"enemy_id": "brute_golem", "weight": 0.15, "count": 2},
		],
	},
	{
		"display_name": "Crybaby Club",
		"phase": "spooky_dusk",
		"duration_s": 60,
		"spawn_interval_s": 0.95,
		"extra_enemy_chance": 0.2,
		"spawns": [
			{"enemy_id": "boo_hoo", "weight": 0.6, "count": 5},
			{"enemy_id": "dart_mite", "weight": 0.2, "count": 6},
			{"enemy_id": "brute_golem", "weight": 0.2, "count": 2},
		],
	},
	{
		"display_name": "Heavy March",
		"phase": "spooky_dusk",
		"duration_s": 60,
		"spawn_interval_s": 0.9,
		"extra_enemy_chance": 0.2,
		"guest_boss": true,
		"spawns": [
			{"enemy_id": "boo_hoo", "weight": 0.35, "count": 5},
			{"enemy_id": "hot_take", "weight": 0.35, "count": 5},
			{"enemy_id": "brute_golem", "weight": 0.3, "count": 3},
		],
	},
	{
		"display_name": "Gremlin Rush",
		"phase": "gremlin_oclock",
		"duration_s": 60,
		"spawn_interval_s": 0.85,
		"extra_enemy_chance": 0.3,
		"spawns": [
			{"enemy_id": "hot_take", "weight": 0.45, "count": 7},
			{"enemy_id": "dart_mite", "weight": 0.2, "count": 8},
			{"enemy_id": "bamboo_bouncer", "weight": 0.35, "count": 6},
		],
	},
	{
		"display_name": "Bedtime Is Cancelled",
		"phase": "gremlin_oclock",
		"duration_s": 60,
		"spawn_interval_s": 0.9,
		"boss_id": "cyclops_dad",
		"extra_enemy_chance": 0.25,
		"spawns": [
			{"enemy_id": "boo_hoo", "weight": 0.4, "count": 7},
			{"enemy_id": "hot_take", "weight": 0.3, "count": 6},
			{"enemy_id": "unbearable_bear", "weight": 0.3, "count": 3},
		],
	},
	{
		"display_name": "Grin and Bear It",
		"phase": "brass_dawn",
		"duration_s": 60,
		"spawn_interval_s": 0.8,
		"extra_enemy_chance": 0.2,
		"guest_boss": true,
		"spawns": [
			{"enemy_id": "unbearable_bear", "weight": 0.35, "count": 4},
			{"enemy_id": "smol_dragon", "weight": 0.35, "count": 4},
			{"enemy_id": "boo_hoo", "weight": 0.3, "count": 7},
		],
	},
	{
		"display_name": "Overlord Showdown",
		"phase": "brass_dawn",
		"duration_s": 60,
		"spawn_interval_s": 0.85,
		"boss_id": "boss_overlord",
		"extra_enemy_chance": 0.2,
		"spawns": [
			{"enemy_id": "smol_dragon", "weight": 0.35, "count": 4},
			{"enemy_id": "hot_take", "weight": 0.35, "count": 7},
			{"enemy_id": "brute_golem", "weight": 0.3, "count": 4},
		],
	},
]


## A copy that a run may change.
static func waves() -> Array[Dictionary]:
	return WAVES.duplicate(true)
