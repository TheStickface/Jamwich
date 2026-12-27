class_name ArenaHeroDef
extends Resource
## Typed reader for one "hero" definition from the registry.

@export var id: String = ""
@export var display_name: String = ""
@export var author: String = "core"
@export var description: String = ""
@export var max_hp: float = 100.0
@export var speed: float = 255.0
@export var pickup_radius: float = 95.0
@export var starting_weapon: String = "pulse_blaster"
@export var color_hex: String = "#50B7BA"
@export var hat_style: String = "beanie"  # "crown", "beanie", "antenna", "none"
@export var sprite_id: String = ""


static func from_dict(id_key: String, d: Dictionary) -> ArenaHeroDef:
	var def := ArenaHeroDef.new()
	def.id = id_key
	def.display_name = str(d.get("display_name", id_key))
	def.author = str(d.get("author", "core"))
	def.description = str(d.get("description", ""))
	def.max_hp = maxf(10.0, float(d.get("max_hp", 100.0)))
	def.speed = maxf(60.0, float(d.get("speed", 255.0)))
	def.pickup_radius = maxf(24.0, float(d.get("pickup_radius", 95.0)))
	def.starting_weapon = str(d.get("starting_weapon", "pulse_blaster"))
	def.color_hex = str(d.get("color_hex", "#50B7BA"))
	def.hat_style = str(d.get("hat_style", "beanie"))
	def.sprite_id = str(d.get("sprite_id", ""))
	return def
