class_name JamTouchButton
extends Control
## A round on-screen button that presses one input action while a finger is on it.
## JamTouchControls places it; its position is the middle of the circle.

@export var action: StringName = &"ui_accept"
@export var label: String = ""
@export var radius: float = 44.0

var _finger: int = -1
var _pressed_frame: int = -1
var _release_due: bool = false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	if not InputMap.has_action(action):
		InputMap.add_action(action)


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or not event is InputEventScreenTouch:
		return
	var touch := event as InputEventScreenTouch
	if touch.pressed and _finger == -1 and touch.position.distance_to(global_position) <= radius * 1.25:
		_finger = touch.index
		_pressed_frame = Engine.get_physics_frames()
		_release_due = false
		Input.action_press(action)
		queue_redraw()
	elif not touch.pressed and touch.index == _finger:
		release()


func _physics_process(_delta: float) -> void:
	if _release_due and Engine.get_physics_frames() > _pressed_frame:
		_release_due = false
		Input.action_release(action)


func _notification(what: int) -> void:
	if what == NOTIFICATION_PAUSED or what == NOTIFICATION_EXIT_TREE:
		release(true)


## A quick tap still lasts one physics frame, so `is_action_just_pressed` in _physics_process sees it.
func release(at_once: bool = false) -> void:
	if _finger == -1 and not _release_due:
		return
	_finger = -1
	if at_once or Engine.get_physics_frames() > _pressed_frame:
		_release_due = false
		Input.action_release(action)
	else:
		_release_due = true
	queue_redraw()


func _draw() -> void:
	var held := _finger != -1
	draw_circle(Vector2.ZERO, radius, Color(0.92, 0.9, 0.85, 0.5 if held else 0.22))
	draw_arc(Vector2.ZERO, radius, 0.0, TAU, 48, Color(0.92, 0.9, 0.85, 0.85), 3.0, true)
	if not label.is_empty():
		var font := ThemeDB.fallback_font
		var font_size := int(radius * 0.42)
		var text_size := font.get_string_size(label, HORIZONTAL_ALIGNMENT_CENTER, -1.0, font_size)
		draw_string(font, Vector2(-text_size.x * 0.5, text_size.y * 0.3), label, HORIZONTAL_ALIGNMENT_LEFT, -1.0,
				font_size, Color(1.0, 1.0, 1.0, 0.9))
