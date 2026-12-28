class_name JamSafeArea
extends MarginContainer
## Fills the screen and keeps its children clear of camera notches, rounded corners and system bars.
## Put HUD controls in it. On a desktop the margins are just `padding`.

signal insets_changed(insets: Vector4)

## Extra room on every side, in layout units.
@export var padding: float = 0.0
## Set by tests to imitate a device; (left, top, right, bottom) in layout units.
var override_insets: Variant = null
var current: Vector4 = Vector4.ZERO


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	get_viewport().size_changed.connect(refresh)
	refresh()


func refresh() -> void:
	var edges: Vector4 = override_insets if override_insets is Vector4 else JamMobile.insets(get_viewport())
	current = edges + Vector4(padding, padding, padding, padding)
	add_theme_constant_override("margin_left", roundi(current.x))
	add_theme_constant_override("margin_top", roundi(current.y))
	add_theme_constant_override("margin_right", roundi(current.z))
	add_theme_constant_override("margin_bottom", roundi(current.w))
	insets_changed.emit(current)
