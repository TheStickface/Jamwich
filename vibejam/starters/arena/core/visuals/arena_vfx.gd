class_name ArenaVfx
extends Node2D
## Nova rings, boss explosions and floating text. Visual only: nothing here deals damage.

var _nova_rings: Array[Dictionary] = []
var _explosions: Array[Dictionary] = []
var _damage_popups: Array[Dictionary] = []


func clear() -> void:
	_nova_rings.clear()
	_explosions.clear()
	_damage_popups.clear()
	queue_redraw()


func add_nova(pos: Vector2, max_radius: float, color: Color, sprite_id: String) -> void:
	_nova_rings.append({"pos": pos, "radius": 12.0, "max_radius": max_radius, "color": color, "alpha": 0.95, "sprite_id": sprite_id, "age": 0.0})


func add_explosion(pos: Vector2, size: float) -> void:
	_explosions.append({"pos": pos, "age": 0.0, "ttl": 0.54, "scale": size})


func add_text(pos: Vector2, text: String, color: Color) -> void:
	_damage_popups.append({"pos": pos, "text": text, "color": color, "age": 0.0, "ttl": 0.65})


func _process(delta: float) -> void:
	var kept_rings: Array[Dictionary] = []
	for ring: Dictionary in _nova_rings:
		ring["age"] = float(ring.get("age", 0.0)) + delta
		ring["radius"] = float(ring["radius"]) + (float(ring["max_radius"]) * 3.6) * delta
		ring["alpha"] = float(ring["alpha"]) - 2.9 * delta
		if float(ring["alpha"]) > 0.02:
			kept_rings.append(ring)
	_nova_rings = kept_rings

	var kept_fx: Array[Dictionary] = []
	for fx: Dictionary in _explosions:
		fx["age"] = float(fx["age"]) + delta
		if float(fx["age"]) < float(fx["ttl"]):
			kept_fx.append(fx)
	_explosions = kept_fx

	var kept_popups: Array[Dictionary] = []
	for pop: Dictionary in _damage_popups:
		pop["age"] = float(pop["age"]) + delta
		pop["pos"] = (pop["pos"] as Vector2) + Vector2(0.0, -34.0 * delta)
		if float(pop["age"]) < float(pop["ttl"]):
			kept_popups.append(pop)
	_damage_popups = kept_popups
	queue_redraw()


func _draw() -> void:
	for ring: Dictionary in _nova_rings:
		var pos := ring["pos"] as Vector2
		var r := float(ring["radius"])
		var alpha := float(ring["alpha"])
		var nova_data := ArenaSprites.get_nova(str(ring.get("sprite_id", "")))
		if not nova_data.is_empty():
			var tex := nova_data["tex"] as Texture2D
			var nf := int(nova_data["frames"])
			var fw := float(nova_data["frame_w"])
			var fh := float(nova_data["frame_h"])
			var fi := mini(nf - 1, int(float(ring.get("age", 0.0)) * 12.0))
			draw_texture_rect_region(tex, Rect2(pos.x - r, pos.y - r, r * 2.0, r * 2.0), Rect2(float(fi) * fw, 0.0, fw, fh), Color(1.0, 1.0, 1.0, alpha))
		else:
			var col := ring["color"] as Color
			col.a = alpha
			draw_arc(pos, r, 0.0, TAU, 40, col, 6.0, true)

	var exp_data := ArenaSprites.get_explosion()
	var exp_tex := exp_data.get("tex", null) as Texture2D
	if exp_tex != null:
		var ef := int(exp_data["frames"])
		var ew := float(exp_data["frame_w"])
		var eh := float(exp_data["frame_h"])
		for fx: Dictionary in _explosions:
			var pos := fx["pos"] as Vector2
			var pct := clampf(float(fx["age"]) / float(fx["ttl"]), 0.0, 0.999)
			var fi := int(pct * float(ef))
			var sz := ew * float(fx.get("scale", 2.0))
			draw_texture_rect_region(exp_tex, Rect2(pos.x - sz * 0.5, pos.y - sz * 0.5, sz, sz), Rect2(float(fi) * ew, 0.0, ew, eh))

	var font := ThemeDB.fallback_font
	if font != null:
		for pop: Dictionary in _damage_popups:
			var col := pop["color"] as Color
			col.a = 1.0 - (float(pop["age"]) / float(pop["ttl"]))
			draw_string(font, pop["pos"] as Vector2, str(pop["text"]), HORIZONTAL_ALIGNMENT_CENTER, -1, 16, col)
