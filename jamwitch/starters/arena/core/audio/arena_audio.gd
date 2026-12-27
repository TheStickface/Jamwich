class_name ArenaAudio
extends Node
## Throttled SFX pool and looping music (CC0 Ninja Adventure audio).

const SFX_STREAMS: Dictionary = {
	"hit": preload("res://assets/ninja_adventure/audio/sfx_hit.wav"),
	"hit_boss": preload("res://assets/ninja_adventure/audio/sfx_hit_boss.wav"),
	"shoot": preload("res://assets/ninja_adventure/audio/sfx_shoot.wav"),
	"nova": preload("res://assets/ninja_adventure/audio/sfx_nova.wav"),
	"dash": preload("res://assets/ninja_adventure/audio/sfx_dash.wav"),
	"xp": preload("res://assets/ninja_adventure/audio/sfx_xp.wav"),
	"level_up": preload("res://assets/ninja_adventure/audio/sfx_level_up.wav"),
	"hurt": preload("res://assets/ninja_adventure/audio/sfx_hurt.wav"),
	"explosion": preload("res://assets/ninja_adventure/audio/sfx_explosion.wav"),
	"ui": preload("res://assets/ninja_adventure/audio/sfx_ui.wav"),
}

const BGM_STREAMS: Dictionary = {
	"arena": preload("res://assets/ninja_adventure/audio/bgm_arena.ogg"),
	"boss": preload("res://assets/ninja_adventure/audio/bgm_boss.ogg"),
}

const SFX_COOLDOWNS: Dictionary = {
	"hit": 0.06,
	"hit_boss": 0.06,
	"xp": 0.05,
	"shoot": 0.08,
	"nova": 0.14,
}

const SFX_VOLUMES_DB: Dictionary = {
	"hit": -9.0,
	"hit_boss": -6.0,
	"shoot": -12.0,
	"nova": -8.0,
	"dash": -9.0,
	"xp": -11.0,
	"level_up": -5.0,
	"hurt": -5.0,
	"explosion": -4.0,
	"ui": -9.0,
}

const POOL_SIZE := 8
const BGM_VOLUME_DB := -14.0

var _sfx_pool: Array[AudioStreamPlayer] = []
var _pool_index: int = 0
var _bgm_player: AudioStreamPlayer = null
var _current_bgm: String = ""
var _last_played_ms: Dictionary = {}
var _muted: bool = false
var _driver_active: bool = true


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_driver_active = AudioServer.get_driver_name() != "Dummy"
	for _i: int in range(POOL_SIZE):
		var player := AudioStreamPlayer.new()
		player.process_mode = Node.PROCESS_MODE_ALWAYS
		add_child(player)
		_sfx_pool.append(player)

	_bgm_player = AudioStreamPlayer.new()
	_bgm_player.process_mode = Node.PROCESS_MODE_ALWAYS
	_bgm_player.volume_db = BGM_VOLUME_DB
	_bgm_player.finished.connect(_on_bgm_finished)
	add_child(_bgm_player)


func play_sfx(sfx_id: String, pitch_jitter: float = 0.06) -> void:
	if _muted or not SFX_STREAMS.has(sfx_id) or _sfx_pool.is_empty():
		return
	var now_ms := Time.get_ticks_msec()
	var cd_ms := int(round(float(SFX_COOLDOWNS.get(sfx_id, 0.0)) * 1000.0))
	if cd_ms > 0 and now_ms - int(_last_played_ms.get(sfx_id, -999999)) < cd_ms:
		return
	_last_played_ms[sfx_id] = now_ms

	var player := _sfx_pool[_pool_index]
	_pool_index = (_pool_index + 1) % _sfx_pool.size()
	player.stream = SFX_STREAMS[sfx_id] as AudioStream
	player.volume_db = float(SFX_VOLUMES_DB.get(sfx_id, -8.0))
	player.pitch_scale = randf_range(1.0 - pitch_jitter, 1.0 + pitch_jitter)
	if _driver_active:
		player.play()


func play_bgm(track_id: String) -> void:
	if _bgm_player == null or not BGM_STREAMS.has(track_id):
		return
	if _current_bgm == track_id and _bgm_player.playing:
		return
	_current_bgm = track_id
	_bgm_player.stream = BGM_STREAMS[track_id] as AudioStream
	_bgm_player.volume_db = BGM_VOLUME_DB
	if not _muted and _driver_active:
		_bgm_player.play()


func stop_bgm() -> void:
	_current_bgm = ""
	if _bgm_player != null:
		_bgm_player.stop()


func _exit_tree() -> void:
	_current_bgm = ""
	for p: AudioStreamPlayer in _sfx_pool:
		if is_instance_valid(p):
			p.stop()
			p.stream = null
	if is_instance_valid(_bgm_player):
		_bgm_player.stop()
		_bgm_player.stream = null


func set_muted(muted: bool) -> void:
	_muted = muted
	if _bgm_player == null:
		return
	if _muted:
		_bgm_player.stop()
	elif not _current_bgm.is_empty() and _driver_active:
		_bgm_player.play()


func is_muted() -> bool:
	return _muted


func _on_bgm_finished() -> void:
	if not _muted and not _current_bgm.is_empty() and _bgm_player != null and _driver_active:
		_bgm_player.play()
