class_name JamTouchControls
extends CanvasLayer
## On-screen controls for phones, in a few lines, and nothing at all on a desktop:
##
##     var touch := JamTouchControls.new()
##     touch.add_stick(&"move_left", &"move_right", &"move_up", &"move_down")
##     touch.add_button(&"dash", "DASH")
##     add_child(touch)
##
## The stick and buttons press the same input actions the keyboard does, so the rest of the game does not
## change. Set `active` to false while a menu is open. Try it on a desktop: jamwich play --device phone

## Shown at all. Defaults to JamMobile.is_touch(); tests set it to true.
var enabled: bool = JamMobile.is_touch()
## Switched off by the game while menus are open; held controls are let go.
var active: bool = true: set = set_active
## Room between the controls and the screen edge, in layout units.
var margin: float = 28.0

var stick: JamTouchStick = null
var buttons: Array[JamTouchButton] = []
var safe_area: JamSafeArea = null


func _init() -> void:
	safe_area = JamSafeArea.new()
	safe_area.name = "SafeArea"
	safe_area.insets_changed.connect(func(_insets: Vector4) -> void: _place())
	add_child(safe_area)


func _ready() -> void:
	if enabled and JamMobile.is_preview():
		Input.emulate_touch_from_mouse = true  # on a desktop the mouse stands in for a finger
	_apply()
	_place()


## A stick in the lower left that presses these four actions.
func add_stick(left: StringName, right: StringName, up: StringName, down: StringName) -> JamTouchStick:
	stick = JamTouchStick.new()
	stick.name = "Stick"
	stick.actions = [left, right, up, down]
	add_child(stick)
	_apply()
	return stick


## A button in the lower right. Each further one sits to the left of the last.
func add_button(action: StringName, label: String = "") -> JamTouchButton:
	var button := JamTouchButton.new()
	button.name = "Button_%s" % action
	button.action = action
	button.label = label
	buttons.append(button)
	add_child(button)
	_apply()
	_place()
	return button


func set_active(value: bool) -> void:
	active = value
	_apply()


func _apply() -> void:
	visible = enabled and active
	if not visible:
		if stick != null:
			stick.release()
		for button: JamTouchButton in buttons:
			button.release(true)


func _place() -> void:
	if not is_inside_tree():
		return
	var area := get_viewport().get_visible_rect().size
	var edges := safe_area.current
	for i: int in buttons.size():
		var button := buttons[i]
		var step := button.radius * 2.0 + margin * 0.5
		button.position = Vector2(area.x - edges.z - margin - button.radius - step * float(i % 2),
				area.y - edges.w - margin - button.radius - step * floorf(i / 2.0))
