class_name ArenaWorldWindow
extends RefCounted
## The live window of the endless meadow: the camera's view plus a fixed ring around it.
## Enemies enter from the ring. Whatever falls out of the far side of it is recycled or put to sleep.

const SPAWN_GAP := 60.0  # keeps big sprites from popping in at the screen edge
const SPAWN_RADIUS := 220.0  # how far past the screen edge enemies may appear
const ACTIVE_RADIUS := 420.0  # how far past the screen edge the world stays simulated


## World-space rectangle the camera shows, ignoring screen shake.
static func view_rect(camera: Camera2D) -> Rect2:
	var size := camera.get_viewport_rect().size / camera.zoom
	return Rect2(camera.global_position - size * 0.5, size)


static func is_active(view: Rect2, pos: Vector2) -> bool:
	return view.grow(ACTIVE_RADIUS).has_point(pos)


## A random point in the off-screen spawn ring, at least min_dist from origin (a point inside the view).
static func random_spawn(view: Rect2, origin: Vector2, min_dist: float) -> Vector2:
	var ring := view.grow(randf_range(SPAWN_GAP, SPAWN_RADIUS))
	var along := randf() * (ring.size.x + ring.size.y)
	var pos := ring.position
	if along < ring.size.x:
		pos += Vector2(along, 0.0 if randf() < 0.5 else ring.size.y)
	else:
		pos += Vector2(0.0 if randf() < 0.5 else ring.size.x, along - ring.size.x)
	var offset := pos - origin
	return pos if offset.length() >= min_dist else origin + offset.normalized() * min_dist
