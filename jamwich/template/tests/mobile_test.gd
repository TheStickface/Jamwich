extends SceneTree
## Headless check of the mobile kit in core/mobile/: fingers on the stick and a button press input actions,
## and the safe area keeps a HUD clear of a camera notch. Run by `jamwich ladder`.

const ACTIONS: Array[StringName] = [&"jam_test_left", &"jam_test_right", &"jam_test_up", &"jam_test_down"]
const BUTTON: StringName = &"jam_test_button"

var _failed: bool = false


func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, what: String) -> void:
	if not ok and not _failed:
		_failed = true
		printerr("JAM_MOBILE_FAIL: ", what)


func _touch(index: int, at: Vector2, pressed: bool) -> void:
	var event := InputEventScreenTouch.new()
	event.index = index
	event.position = at
	event.pressed = pressed
	root.push_input(event, true)


func _drag(index: int, at: Vector2) -> void:
	var event := InputEventScreenDrag.new()
	event.index = index
	event.position = at
	root.push_input(event, true)


func _run() -> void:
	await process_frame
	var touch := JamTouchControls.new()
	touch.enabled = true
	var stick := touch.add_stick(ACTIONS[0], ACTIONS[1], ACTIONS[2], ACTIONS[3])
	var button := touch.add_button(BUTTON, "A")
	root.add_child(touch)
	await process_frame
	var area := stick.size
	_check(area.x > 100.0 and area.y > 100.0, "the stick does not fill the screen: %s" % area)

	# A finger above the stick's zone belongs to the HUD.
	_touch(0, Vector2(area.x * 0.2, area.y * 0.1), true)
	_drag(0, Vector2(area.x * 0.2 + stick.radius, area.y * 0.1))
	_check(stick.direction == Vector2.ZERO, "a touch at the top of the screen moved the stick")
	_touch(0, Vector2(area.x * 0.2, area.y * 0.1), false)

	# A full push to the right, while a second finger holds the button.
	var start := Vector2(area.x * 0.2, area.y * 0.7)
	_touch(0, start, true)
	_drag(0, start + Vector2(stick.radius, 0.0))
	_check(Input.get_action_strength(ACTIONS[1]) > 0.95, "a full push right is not a full 'right' action")
	_check(Input.get_action_strength(ACTIONS[0]) == 0.0, "a push right also pressed 'left'")
	_check(Input.get_vector(ACTIONS[0], ACTIONS[1], ACTIONS[2], ACTIONS[3]).x > 0.95, "Input.get_vector ignores the stick")
	_touch(1, button.global_position, true)
	_check(Input.is_action_pressed(BUTTON), "a finger on the button did not press its action")
	_drag(0, start + Vector2(0.0, -stick.radius * 3.0))
	_check(Input.get_action_strength(ACTIONS[2]) > 0.95, "a push up past the stick's edge is not a full 'up' action")
	_touch(1, button.global_position, false)
	await physics_frame
	await physics_frame
	_check(not Input.is_action_pressed(BUTTON), "the button stayed pressed after the finger left")
	_check(stick.direction.y < -0.95, "lifting the second finger let go of the stick")

	# A menu opens: everything is let go and hidden.
	touch.active = false
	_check(not touch.visible and stick.direction == Vector2.ZERO, "switching the controls off did not let go")
	_check(Input.get_action_strength(ACTIONS[2]) == 0.0, "an action stayed pressed after the controls were switched off")
	touch.active = true

	# A notch on the left pushes the HUD and the buttons inwards.
	var hud := JamSafeArea.new()
	var content := Control.new()
	hud.add_child(content)
	root.add_child(hud)
	hud.override_insets = Vector4(60.0, 0.0, 0.0, 30.0)
	hud.refresh()
	await process_frame
	_check(content.global_position.x >= 60.0, "the safe area did not move its content off the notch")
	var before := button.position
	touch.safe_area.override_insets = Vector4(0.0, 0.0, 50.0, 0.0)
	touch.safe_area.refresh()
	_check(is_equal_approx(before.x - button.position.x, 50.0), "the button did not move clear of the right edge")

	touch.queue_free()
	hud.queue_free()
	await process_frame
	if _failed:
		quit(1)
		return
	print("JAM_MOBILE_OK")
	quit(0)
