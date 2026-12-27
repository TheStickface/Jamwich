class_name ArenaInput
extends RefCounted
## Binds the movement and dash actions if the InputMap does not have them.


static func ensure_actions() -> void:
	_ensure_keys("move_up", [KEY_W, KEY_UP])
	_ensure_keys("move_down", [KEY_S, KEY_DOWN])
	_ensure_keys("move_left", [KEY_A, KEY_LEFT])
	_ensure_keys("move_right", [KEY_D, KEY_RIGHT])
	_ensure_keys("dash", [KEY_SPACE, KEY_SHIFT])


static func _ensure_keys(action_name: String, keys: Array[int]) -> void:
	if not InputMap.has_action(action_name):
		InputMap.add_action(action_name)
	var existing: Array[InputEvent] = InputMap.action_get_events(action_name)
	for key_code: int in keys:
		var found := false
		for ev: InputEvent in existing:
			if ev is InputEventKey and (ev as InputEventKey).keycode == key_code:
				found = true
				break
		if not found:
			var key_ev := InputEventKey.new()
			key_ev.keycode = key_code as Key
			InputMap.action_add_event(action_name, key_ev)
