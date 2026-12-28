class_name ArenaHudLayer
extends CanvasLayer
## Live HUD, announcement banner and the host of the overlay panels.

signal hero_selected(hero_id: String)
signal upgrade_chosen(choice: Dictionary)
signal restart_requested()
signal audio_toggled(muted: bool)

var overlays: ArenaOverlayPanels = null

var _safe: Control = null  # the screen without notches and rounded corners; the HUD lives in it
var _hud_panel: PanelContainer = null
var _hud_box: VBoxContainer = null
var _hp_bar: ProgressBar = null
var _xp_bar: ProgressBar = null
var _info_label: Label = null
var _loadout_label: Label = null
var _audio_btn: Button = null
var _audio_muted: bool = false
var _banner: VBoxContainer = null
var _banner_title: Label = null
var _banner_sub: Label = null
var _banner_tween: Tween = null


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_build_hud()
	_build_banner()
	overlays = ArenaOverlayPanels.new()
	overlays.hero_selected.connect(func(hid: String) -> void: hero_selected.emit(hid))
	overlays.upgrade_chosen.connect(func(c: Dictionary) -> void: upgrade_chosen.emit(c))
	overlays.restart_requested.connect(func() -> void: restart_requested.emit())
	add_child(overlays)


func _build_hud() -> void:
	var safe_area := JamSafeArea.new()
	add_child(safe_area)
	_safe = Control.new()
	_safe.mouse_filter = Control.MOUSE_FILTER_IGNORE
	safe_area.add_child(_safe)

	_hud_panel = PanelContainer.new()
	_hud_panel.position = Vector2(16.0, 12.0)
	_hud_panel.visible = false
	var panel_style := StyleBoxFlat.new()
	panel_style.bg_color = Color(0.08, 0.14, 0.17, 0.78)
	panel_style.border_color = ArenaPalette.conductor()
	panel_style.set_border_width_all(2)
	panel_style.set_corner_radius_all(8)
	panel_style.content_margin_left = 10.0
	panel_style.content_margin_right = 10.0
	panel_style.content_margin_top = 8.0
	panel_style.content_margin_bottom = 8.0
	_hud_panel.add_theme_stylebox_override("panel", panel_style)
	_safe.add_child(_hud_panel)

	_hud_box = VBoxContainer.new()
	_hud_box.add_theme_constant_override("separation", 6)
	_hud_panel.add_child(_hud_box)

	var bar_bg := StyleBoxFlat.new()
	bar_bg.bg_color = Color(0.11, 0.15, 0.19, 0.92)
	bar_bg.set_corner_radius_all(4)

	var hp_fill := StyleBoxFlat.new()
	hp_fill.bg_color = Color("#E05A47")
	hp_fill.set_corner_radius_all(4)

	var xp_fill := StyleBoxFlat.new()
	xp_fill.bg_color = ArenaPalette.water_light()
	xp_fill.set_corner_radius_all(4)

	_hp_bar = ProgressBar.new()
	_hp_bar.custom_minimum_size = Vector2(240.0, 20.0)
	_hp_bar.show_percentage = true
	_hp_bar.add_theme_stylebox_override("background", bar_bg)
	_hp_bar.add_theme_stylebox_override("fill", hp_fill)
	_hud_box.add_child(_hp_bar)

	_xp_bar = ProgressBar.new()
	_xp_bar.custom_minimum_size = Vector2(240.0, 12.0)
	_xp_bar.show_percentage = false
	_xp_bar.add_theme_stylebox_override("background", bar_bg)
	_xp_bar.add_theme_stylebox_override("fill", xp_fill)
	_hud_box.add_child(_xp_bar)

	_info_label = Label.new()
	_info_label.add_theme_font_size_override("font_size", 15)
	_info_label.add_theme_color_override("font_color", Color.WHITE)
	_hud_box.add_child(_info_label)

	_loadout_label = Label.new()
	_loadout_label.add_theme_font_size_override("font_size", 13)
	_loadout_label.add_theme_color_override("font_color", Color("#E6DEC8"))
	_hud_box.add_child(_loadout_label)

	_audio_btn = Button.new()
	_audio_btn.focus_mode = Control.FOCUS_NONE  # Space is dash; a focused button would toggle on every dash
	_audio_btn.text = "Audio: ON"
	_audio_btn.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_audio_btn.offset_left = -126.0
	_audio_btn.offset_right = -18.0
	_audio_btn.offset_top = 14.0
	_audio_btn.offset_bottom = 44.0
	_audio_btn.pressed.connect(func() -> void:
		_audio_muted = not _audio_muted
		_audio_btn.text = "Audio: OFF" if _audio_muted else "Audio: ON"
		audio_toggled.emit(_audio_muted)
	)
	_safe.add_child(_audio_btn)


func _build_banner() -> void:
	_banner = VBoxContainer.new()
	_banner.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	_banner.offset_top = 150.0
	_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_banner.modulate.a = 0.0
	add_child(_banner)
	_banner_title = _make_banner_label(38, ArenaPalette.hero_accent())
	_banner_sub = _make_banner_label(19, Color.WHITE)


func _make_banner_label(font_size: int, color: Color) -> Label:
	var label := Label.new()
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_outline_color", Color("#182026"))
	label.add_theme_constant_override("outline_size", 8)
	_banner.add_child(label)
	return label


## Big announcement that fades by itself. A newer one replaces the current one.
func show_banner(title: String, subtitle: String) -> void:
	_banner_title.text = title
	_banner_sub.text = subtitle
	if _banner_tween != null:
		_banner_tween.kill()
	_banner.modulate.a = 1.0
	_banner_tween = create_tween()
	_banner_tween.tween_interval(2.6)
	_banner_tween.tween_property(_banner, "modulate:a", 0.0, 0.6)


func set_hud_visible(show_hud: bool) -> void:
	if _hud_panel != null:
		_hud_panel.visible = show_hud


func update_hud(state: Dictionary) -> void:
	if _hp_bar == null:
		return
	var max_hp := maxf(1.0, float(state.get("max_hp", 100.0)))
	_hp_bar.max_value = max_hp
	_hp_bar.value = float(state.get("hp", max_hp))

	var xp_next := maxi(1, int(state.get("xp_to_next", 35)))
	_xp_bar.max_value = float(xp_next)
	_xp_bar.value = float(state.get("xp", 0))

	var dash_pct := int(round(float(state.get("dash_ready", 1.0)) * 100.0))
	_info_label.text = "%s / %s  •  %s\nLVL %d  •  %s  •  Kills %d  •  Dash %d%%" % [
		format_clock(float(state.get("elapsed_s", 0.0))),
		format_clock(float(state.get("run_length_s", 0.0))),
		str(state.get("phase_label", "")),
		int(state.get("level", 1)),
		str(state.get("wave_label", "W1")),
		int(state.get("kills", 0)),
		dash_pct,
	]

	var w_list: Variant = state.get("weapons", [])
	var w_text := ""
	if w_list is Array:
		w_text = ", ".join(PackedStringArray(w_list as Array))
	_loadout_label.text = "Weapons: %s  |  Relics: %d" % [w_text, int(state.get("relic_count", 0))]


static func format_clock(seconds: float) -> String:
	return "%d:%02d" % [int(seconds) / 60, int(seconds) % 60]
