class_name ArenaEnemyDef
extends Resource
## Typed reader for one "enemy" or "boss" definition from the registry.

@export var id: String = ""
@export var display_name: String = ""
@export var author: String = "core"
@export var max_hp: float = 30.0
@export var speed: float = 95.0
@export var contact_damage: float = 8.0
@export var xp_value: int = 10
@export var radius: float = 16.0
@export var color_hex: String = "#47854A"
@export var is_boss: bool = false
@export var shape: String = "circle"  # "circle", "diamond", "hex", "square"
@export var sprite_id: String = ""


static func from_dict(id_key: String, d: Dictionary, boss: bool = false) -> ArenaEnemyDef:
	var def := ArenaEnemyDef.new()
	def.id = id_key
	def.display_name = str(d.get("display_name", id_key))
	def.author = str(d.get("author", "core"))
	def.max_hp = maxf(1.0, float(d.get("max_hp", 30.0)))
	def.speed = maxf(10.0, float(d.get("speed", 95.0)))
	def.contact_damage = maxf(1.0, float(d.get("contact_damage", 8.0)))
	def.xp_value = maxi(1, int(d.get("xp_value", 10)))
	def.radius = maxf(6.0, float(d.get("radius", 16.0)))
	def.color_hex = str(d.get("color_hex", "#47854A"))
	def.is_boss = boss
	def.shape = str(d.get("shape", "circle"))
	def.sprite_id = str(d.get("sprite_id", ""))
	return def
