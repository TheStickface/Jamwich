class_name ArenaOverlayPanels
extends Control
## Hero select, level-up draft and run summary panels.

signal hero_selected(hero_id: String)
signal upgrade_chosen(choice: Dictionary)
signal restart_requested()

var _hero_panel: PanelContainer = null
var _draft_panel: PanelContainer = null
var _end_panel: PanelContainer = null


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	process_mode = Node.PROCESS_MODE_ALWAYS


func show_hero_select() -> void:
	_clear_panels()
	_hero_panel = _make_card_panel(640.0)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 12)
	_hero_panel.add_child(vbox)

	var title := Label.new()
	title.text = str(ProjectSettings.get_setting("application/config/name")).to_upper()
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 40)
	title.add_theme_color_override("font_color", ArenaPalette.conductor())
	vbox.add_child(title)

	var sub := Label.new()
	var slice_ids := ArenaContent.get_slice_ids()
	var how := "Drag to move • DASH button" if JamMobile.is_touch() else "WASD/Arrows move • Space dash"
	sub.text = "Pick a hero • %d slice(s) loaded • %s" % [slice_ids.size(), how]
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 15)
	sub.add_theme_color_override("font_color", ArenaPalette.architecture())
	vbox.add_child(sub)

	var hero_ids := ArenaContent.get_sorted_hero_ids()
	var scroll := ScrollContainer.new()  # slices add heroes, so the list has to be able to scroll
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size = Vector2(0.0, 180.0 * float(mini(3, ceili(hero_ids.size() / 4.0))))
	vbox.add_child(scroll)

	var grid := GridContainer.new()
	grid.columns = clampi(hero_ids.size(), 1, 4)
	grid.size_flags_horizontal = Control.SIZE_EXPAND | Control.SIZE_SHRINK_CENTER
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	scroll.add_child(grid)

	for hid: String in hero_ids:
		var h := ArenaContent.get_hero(hid)
		if h == null:
			continue
		var btn := Button.new()
		btn.custom_minimum_size = Vector2(180.0, 168.0)
		var content := VBoxContainer.new()
		content.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		content.alignment = BoxContainer.ALIGNMENT_CENTER
		content.mouse_filter = Control.MOUSE_FILTER_IGNORE
		content.add_theme_constant_override("separation", 4)
		btn.add_child(content)

		if ArenaSprites.has_hero(h.sprite_id):
			var h_data := ArenaSprites.get_hero(h.sprite_id)
			var face := TextureRect.new()
			face.texture = h_data["face"] as Texture2D
			face.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			face.custom_minimum_size = Vector2(52.0, 52.0)
			face.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
			face.mouse_filter = Control.MOUSE_FILTER_IGNORE
			content.add_child(face)

		var lbl := Label.new()
		lbl.text = "%s\nby %s\n%s" % [h.display_name, h.author, h.description]
		lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		lbl.custom_minimum_size = Vector2(160.0, 0.0)
		lbl.add_theme_font_size_override("font_size", 12)
		lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		content.add_child(lbl)

		btn.pressed.connect(func() -> void:
			_clear_panels()
			hero_selected.emit(hid)
		)
		grid.add_child(btn)

	add_child(_hero_panel)
	_center_panel(_hero_panel)


func show_level_up_draft(choices: Array[Dictionary]) -> void:
	_clear_panels()
	_draft_panel = _make_card_panel(680.0)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 12)
	_draft_panel.add_child(vbox)

	var title := Label.new()
	title.text = "LEVEL UP — CHOOSE ONE"
	if not choices.is_empty() and str(choices[0].get("kind", "")) == "perk":
		title.text = "%s HIT LV %d — PICK A BONUS" % [str(choices[0]["weapon_name"]).to_upper(), int(choices[0]["weapon_level"])]
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 28)
	title.add_theme_color_override("font_color", ArenaPalette.hero_accent())
	vbox.add_child(title)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 12)
	vbox.add_child(row)

	for choice: Dictionary in choices:
		var btn := Button.new()
		btn.custom_minimum_size = Vector2(198.0, 178.0)
		var content := VBoxContainer.new()
		content.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		content.alignment = BoxContainer.ALIGNMENT_CENTER
		content.mouse_filter = Control.MOUSE_FILTER_IGNORE
		content.add_theme_constant_override("separation", 4)
		btn.add_child(content)

		var icon_tex := ArenaSprites.get_icon(str(choice.get("icon_id", "")))
		if icon_tex != null:
			var icon_rect := TextureRect.new()
			icon_rect.texture = icon_tex
			icon_rect.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			icon_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			icon_rect.custom_minimum_size = Vector2(36.0, 36.0)
			icon_rect.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
			icon_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
			content.add_child(icon_rect)

		var lbl := Label.new()
		lbl.text = "[%s]\n%s\nby %s\n%s" % [
			str(choice.get("tag", "")),
			str(choice.get("title", "")),
			str(choice.get("author", "core")),
			str(choice.get("description", "")),
		]
		lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		lbl.custom_minimum_size = Vector2(176.0, 0.0)
		lbl.add_theme_font_size_override("font_size", 12)
		lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		content.add_child(lbl)

		btn.pressed.connect(func() -> void:
			_clear_panels()
			upgrade_chosen.emit(choice)
		)
		row.add_child(btn)

	add_child(_draft_panel)
	_center_panel(_draft_panel)


func show_run_summary(summary: Dictionary) -> void:
	_clear_panels()
	_end_panel = _make_card_panel(440.0)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 12)
	_end_panel.add_child(vbox)

	var victory := bool(summary.get("victory", false))
	var title := Label.new()
	title.text = "VICTORY!" if victory else "RUN OVER"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 34)
	title.add_theme_color_override("font_color", ArenaPalette.conductor() if victory else Color("#E05A47"))
	vbox.add_child(title)

	var stats := Label.new()
	stats.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	stats.text = "%s\nWave %d  •  Level %d  •  Kills %d  •  %s" % [
		str(summary.get("phase_label", "")),
		int(summary.get("wave", 1)),
		int(summary.get("level", 1)),
		int(summary.get("kills", 0)),
		ArenaHudLayer.format_clock(float(summary.get("elapsed_s", 0.0))),
	]
	vbox.add_child(stats)

	var btn := Button.new()
	btn.text = "PLAY AGAIN"
	btn.custom_minimum_size = Vector2(200.0, 48.0)
	btn.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	btn.pressed.connect(func() -> void:
		_clear_panels()
		restart_requested.emit()
	)
	vbox.add_child(btn)

	add_child(_end_panel)
	_center_panel(_end_panel)


func hide_all() -> void:
	_clear_panels()


func _clear_panels() -> void:
	for child: Node in get_children():
		child.queue_free()
	_hero_panel = null
	_draft_panel = null
	_end_panel = null


func _make_card_panel(min_width: float) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(min_width, 200.0)
	panel.mouse_filter = Control.MOUSE_FILTER_STOP
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.08, 0.14, 0.17, 0.94)
	style.border_color = ArenaPalette.conductor()
	style.set_border_width_all(3)
	style.set_corner_radius_all(12)
	style.content_margin_left = 22.0
	style.content_margin_right = 22.0
	style.content_margin_top = 18.0
	style.content_margin_bottom = 18.0
	panel.add_theme_stylebox_override("panel", style)
	return panel


func _center_panel(panel: PanelContainer) -> void:
	panel.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	panel.grow_vertical = Control.GROW_DIRECTION_BOTH
