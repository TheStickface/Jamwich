class_name JamTouchStick
extends Control
## A thumbstick that appears where a finger lands in its zone and presses four input actions with the
## strength of the push. Game code keeps reading Input.get_vector() and never learns about touch.

signal moved(direction: Vector2)

## How far the knob travels, in layout units.
@export var radius: float = 96.0
## Pushes shorter than this share of the radius count as no push.
@export var deadzone: float = 0.12
## The part of the screen that starts the stick, as fractions of its size. The top is left free for the HUD.
@export var zone: Rect2 = Rect2(0.0, 0.25, 0.5, 0.75)

var actions: Array[StringName] = [&"ui_left", &"ui_right", &"ui_up", &"ui_down"]  # left, right, up, down
var direction: Vector2 = Vector2.ZERO
var _finger: int = -1
var _origin: Vector2 = Vector2.ZERO
var _knob: Vector2 = Vector2.ZERO
var _used: bool = false
var _held: Array[bool] = [false, false, false, false]  # which actions this stick is pressing


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for action: StringName in actions:
		if not InputMap.has_action(action):
			InputMap.add_action(action)


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if touch.pressed and _finger == -1 and _in_zone(touch.position):
			_finger = touch.index
			_origin = touch.position
			_used = true
			_push(touch.position)
		elif not touch.pressed and touch.index == _finger:
			release()
	elif event is InputEventScreenDrag and (event as InputEventScreenDrag).index == _finger:
		_push((event as InputEventScreenDrag).position)


func _notification(what: int) -> void:
	if what == NOTIFICATION_PAUSED or what == NOTIFICATION_EXIT_TREE:
		release()


## Let go of the stick, for example when a menu opens.
func release() -> void:
	_finger = -1
	_set_direction(Vector2.ZERO)


func _in_zone(at: Vector2) -> bool:
	return Rect2(zone.position * size, zone.size * size).has_point(at)


func _push(at: Vector2) -> void:
	var pull := at - _origin
	if pull.length() > radius:  # the stick follows a thumb that drifts past its edge
		_origin = at - pull.normalized() * radius
		pull = at - _origin
	_knob = _origin + pull
	var amount := pull.length() / maxf(radius, 1.0)
	if amount <= deadzone:
		_set_direction(Vector2.ZERO)
	else:
		_set_direction(pull.normalized() * clampf((amount - deadzone) / (1.0 - deadzone), 0.0, 1.0))


func _set_direction(value: Vector2) -> void:
	direction = value
	var strengths: Array[float] = [-value.x, value.x, -value.y, value.y]
	for i: int in actions.size():
		if strengths[i] > 0.0:
			Input.action_press(actions[i], strengths[i])
			_held[i] = true
		elif _held[i]:  # only what the stick pressed; a key held for the same action is left alone
			Input.action_release(actions[i])
			_held[i] = false
	moved.emit(value)
	queue_redraw()


func _draw() -> void:
	var held := _finger != -1
	if not held and _used:
		return  # after the first use the stick only shows under the thumb
	var middle := _origin if held else Vector2(radius * 1.6, size.y - radius * 1.6)
	var tint := Color(0.92, 0.9, 0.85, 0.85 if held else 0.4)
	draw_arc(middle, radius, 0.0, TAU, 48, tint, 3.0, true)
	draw_circle(_knob if held else middle, radius * 0.42, Color(tint, tint.a * 0.55))
