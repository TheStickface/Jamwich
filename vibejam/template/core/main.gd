extends Control
## Placeholder main scene: lists what the slices registered. Replace it with your game.

@onready var _label: Label = $Label


func _ready() -> void:
	var registry: Node = get_node("/root/JamRegistry")
	registry.call("ensure_loaded")
	var lines: PackedStringArray = ["@@JAM_NAME@@", ""]
	var kinds: Array = registry.call("get_kinds") as Array
	for kind: Variant in kinds:
		var defs: Dictionary = registry.call("get_kind", kind) as Dictionary
		for id: Variant in defs.keys():
			var def: Dictionary = defs[id] as Dictionary
			lines.append("%s '%s' by %s" % [kind, id, def.get("author", "?")])
	_label.text = "\n".join(lines)
