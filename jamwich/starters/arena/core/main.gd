class_name ArenaMain
extends Node
## Entry point: connects the arena, the HUD and the audio player.

var arena: JamArena = null
var hud: ArenaHudLayer = null
var audio: ArenaAudio = null
var touch: JamTouchControls = null  # on-screen stick and dash button; shows on phones only


func _enter_tree() -> void:
	ArenaInput.ensure_actions()


func _ready() -> void:
	ArenaContent.ensure_loaded()
	audio = ArenaAudio.new()
	audio.name = "Audio"
	add_child(audio)

	arena = JamArena.new()
	arena.name = "Arena"
	arena.hud_state_changed.connect(_on_hud_state_changed)
	arena.level_up_choices_ready.connect(_on_level_up_choices)
	arena.run_finished.connect(_on_run_finished)
	arena.sfx_requested.connect(func(sfx_id: String) -> void: audio.play_sfx(sfx_id))
	arena.boss_state_changed.connect(func(active: bool) -> void:
		audio.play_bgm("boss" if active else "arena")
	)
	add_child(arena)

	touch = JamTouchControls.new()
	touch.name = "TouchControls"
	touch.add_stick(&"move_left", &"move_right", &"move_up", &"move_down")
	touch.add_button(&"dash", "DASH")
	touch.active = false
	add_child(touch)

	hud = ArenaHudLayer.new()
	hud.name = "HudLayer"
	hud.hero_selected.connect(start_run)
	hud.upgrade_chosen.connect(_on_upgrade_chosen)
	hud.restart_requested.connect(_on_restart_requested)
	hud.audio_toggled.connect(func(muted: bool) -> void: audio.set_muted(muted))
	add_child(hud)

	arena.announced.connect(hud.show_banner)

	hud.overlays.show_hero_select()


func start_run(hero_id: String) -> void:
	get_tree().paused = false
	touch.active = true
	hud.overlays.hide_all()
	hud.set_hud_visible(true)
	audio.play_sfx("ui")
	audio.play_bgm("arena")
	arena.start_run(hero_id)


func _on_hud_state_changed(state: Dictionary) -> void:
	hud.update_hud(state)


func _on_level_up_choices(choices: Array[Dictionary]) -> void:
	get_tree().paused = true
	touch.active = false
	audio.play_sfx("level_up")
	hud.overlays.show_level_up_draft(choices)


func _on_upgrade_chosen(choice: Dictionary) -> void:
	audio.play_sfx("ui")
	arena.apply_upgrade_choice(choice)
	# Picking can open a follow-up draft (weapon bonus or a second level-up).
	get_tree().paused = arena.is_draft_open()
	touch.active = not get_tree().paused


func _on_run_finished(summary: Dictionary) -> void:
	get_tree().paused = false
	touch.active = false
	audio.play_sfx("level_up" if bool(summary.get("victory", false)) else "hurt")
	hud.overlays.show_run_summary(summary)


func _on_restart_requested() -> void:
	audio.play_sfx("ui")
	audio.stop_bgm()
	hud.set_hud_visible(false)
	hud.overlays.show_hero_select()
