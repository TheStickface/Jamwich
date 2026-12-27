class_name ArenaPalette
extends RefCounted
## The colors the arena draws its HUD, hats and effects with.


static func ground() -> Color:
	return Color("#47854A")


static func architecture() -> Color:
	return Color("#B4A58F")


static func conductor() -> Color:
	return Color("#DDAC3F")


static func water_light() -> Color:
	return Color("#50B7BA")


static func water_dark() -> Color:
	return Color("#156B7F")


static func hero_accent() -> Color:
	return Color("#FD9F07")


## A "#RRGGBB" string from a definition, or the fallback when it is not a color.
static func parse_hex(hex_str: String, fallback: Color = Color.WHITE) -> Color:
	var cleaned := hex_str.strip_edges()
	if cleaned.is_empty():
		return fallback
	if not cleaned.begins_with("#"):
		cleaned = "#" + cleaned
	if not cleaned.is_valid_html_color():
		return fallback
	return Color.html(cleaned)
