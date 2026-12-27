class_name ArenaRelicDef
extends Resource
## Typed reader for one "relic" definition from the registry.

@export var id: String = ""
@export var display_name: String = ""
@export var author: String = "core"
@export var description: String = ""
@export var stat_modifiers: Dictionary = {}
@export var color_hex: String = "#DDAC3F"
@export var icon_id: String = ""


static func from_dict(id_key: String, d: Dictionary) -> ArenaRelicDef:
	var def := ArenaRelicDef.new()
	def.id = id_key
	def.display_name = str(d.get("display_name", id_key))
	def.author = str(d.get("author", "core"))
	def.description = str(d.get("description", ""))
	var raw_mods: Variant = d.get("stat_modifiers", {})
	if raw_mods is Dictionary:
		def.stat_modifiers = (raw_mods as Dictionary).duplicate()
	def.color_hex = str(d.get("color_hex", "#DDAC3F"))
	def.icon_id = str(d.get("icon_id", ""))
	return def
