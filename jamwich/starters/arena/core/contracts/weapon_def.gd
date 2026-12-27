class_name ArenaWeaponDef
extends Resource
## Typed reader for one "weapon" definition from the registry.

@export var id: String = ""
@export var display_name: String = ""
@export var author: String = "core"
@export var description: String = ""
@export var damage: float = 12.0
@export var cooldown: float = 0.75
@export var projectile_speed: float = 550.0
@export var projectile_count: int = 1
@export var spread_deg: float = 0.0
@export var pierce: int = 1
@export var range_px: float = 480.0
@export var color_hex: String = "#50B7BA"
@export var attack_kind: String = "projectile"  # "projectile", "nova", "custom"
@export var behavior_script_path: String = ""
@export var sprite_id: String = ""
@export var icon_id: String = ""


static func from_dict(id_key: String, d: Dictionary) -> ArenaWeaponDef:
	var def := ArenaWeaponDef.new()
	def.id = id_key
	def.display_name = str(d.get("display_name", id_key))
	def.author = str(d.get("author", "core"))
	def.description = str(d.get("description", ""))
	def.damage = float(d.get("damage", 12.0))
	def.cooldown = maxf(0.08, float(d.get("cooldown", 0.75)))
	def.projectile_speed = maxf(0.0, float(d.get("projectile_speed", 550.0)))
	def.projectile_count = maxi(1, int(d.get("projectile_count", 1)))
	def.spread_deg = maxf(0.0, float(d.get("spread_deg", 0.0)))
	def.pierce = maxi(1, int(d.get("pierce", 1)))
	def.range_px = maxf(40.0, float(d.get("range_px", 480.0)))
	def.color_hex = str(d.get("color_hex", "#50B7BA"))
	def.attack_kind = str(d.get("attack_kind", "projectile"))
	def.behavior_script_path = str(d.get("behavior_script_path", ""))
	def.sprite_id = str(d.get("sprite_id", ""))
	def.icon_id = str(d.get("icon_id", ""))
	return def
