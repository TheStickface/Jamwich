class_name ArenaHat
extends Node2D
## Tiny pixel hats drawn on the 16x16 sprite grid, for heroes (hat_style) and fancy enemies.

# One character per pixel, bottom row sits on the head: o outline, b brass, a amber, t teal, w turquoise, c cream.
const STYLES: Dictionary = {
	"crown": [
		"o..o..o",
		"bo.b.ob",
		"bbobobb",
		"babbbab",
		"ooooooo",
	],
	"beanie": [
		"....a....",
		"..ooooo..",
		".owwtwwo.",
		"owwtttwwo",
		"ottttttto",
	],
	"antenna": [
		".aa.",
		".aa.",
		"..o.",
		"..o.",
		".ooo",
	],
	"tophat": [
		"..ooooo..",
		"..ottto..",
		"..ottto..",
		"..oaaao..",
		"ooooooooo",
	],
	"party": [
		"...c...",
		"...a...",
		"..awa..",
		"..waw..",
		".awawa.",
		"ooooooo",
	],
}

const OUTLINE := Color("#182026")

var _rows: Array = []
var _px: float = 2.0


static func create(style: String, pixel_size: float, head_top_y: float) -> ArenaHat:
	var hat := ArenaHat.new()
	hat.name = "Hat"
	hat._rows = STYLES.get(style, []) as Array
	hat._px = pixel_size
	hat.position = Vector2(0.0, head_top_y)
	return hat


func _draw() -> void:
	var colors := {
		"o": OUTLINE,
		"b": ArenaPalette.conductor(),
		"a": ArenaPalette.hero_accent(),
		"t": ArenaPalette.water_dark(),
		"w": ArenaPalette.water_light(),
		"c": ArenaPalette.architecture(),
	}
	for y: int in range(_rows.size()):
		var row := str(_rows[y])
		for x: int in range(row.length()):
			if colors.has(row[x]):
				var at := Vector2(float(x) - float(row.length()) * 0.5, float(y - _rows.size())) * _px
				draw_rect(Rect2(at, Vector2(_px, _px)), colors[row[x]] as Color, true)
