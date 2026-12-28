class_name JamMobile
extends RefCounted
## What a game needs to know about the screen it runs on. On a phone this reads the device; on a desktop,
## `jamwich play --device phone` passes the two flags below, so a phone can be imitated without one.
## Both flags only change how the game is shown and controlled, never how it plays.

const TOUCH_FLAG := "--jam-touch"
const SAFE_AREA_FLAG := "--jam-safe-area="  # left,top,right,bottom in window pixels


## True when the player has fingers instead of a keyboard: show on-screen controls.
static func is_touch() -> bool:
	return OS.has_feature("mobile") or is_preview()


## True on a desktop that is imitating a phone.
static func is_preview() -> bool:
	return not OS.has_feature("mobile") and OS.get_cmdline_user_args().has(TOUCH_FLAG)


## The screen edges a camera notch, rounded corner or system bar covers, as (left, top, right, bottom)
## in window pixels.
static func window_insets() -> Vector4:
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with(SAFE_AREA_FLAG):
			var parts := arg.trim_prefix(SAFE_AREA_FLAG).split_floats(",")
			if parts.size() == 4:
				return Vector4(parts[0], parts[1], parts[2], parts[3])
	if not OS.has_feature("mobile"):
		return Vector4.ZERO
	var window := Vector2(DisplayServer.window_get_size())
	var safe := Rect2(DisplayServer.get_display_safe_area())
	if safe.size.x <= 0.0 or safe.size.y <= 0.0:
		return Vector4.ZERO
	return Vector4(maxf(safe.position.x, 0.0), maxf(safe.position.y, 0.0),
			maxf(window.x - safe.end.x, 0.0), maxf(window.y - safe.end.y, 0.0))


## The same edges in the units a Control is laid out in, which differ from pixels when the window is stretched.
static func insets(viewport: Viewport) -> Vector4:
	var edges := window_insets()
	var window := Vector2(DisplayServer.window_get_size())
	if viewport == null or edges == Vector4.ZERO or window.x < 1.0 or window.y < 1.0:
		return Vector4.ZERO
	var scale := viewport.get_visible_rect().size / window
	return Vector4(edges.x * scale.x, edges.y * scale.y, edges.z * scale.x, edges.w * scale.y)
