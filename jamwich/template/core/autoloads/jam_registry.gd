extends Node
## Autoload. Finds every @@SLICES@@/<handle>/<idea>/slice.gd and lets it register content.
## Discovery is by folder, so core/ never names a slice and slices never need a core/ edit.
## The game's own content, core/content/base_content.gd, is loaded first when the game has one.
##
## Content is grouped by kind (for example "weapon"). Each definition is a Dictionary of fields.
## The registry stamps `author` (the handle folder) and `slice_id` on it; a slice cannot set them.

const SLICES_DIR := "@@SLICES@@"
const SLICE_ENTRY_FILE := "slice.gd"
const BASE_CONTENT := "core/content/base_content.gd"
const BASE_AUTHOR := "core"

var _kinds: Dictionary = {}          # kind -> { id -> Dictionary }
var _slices: Array[JamSlice] = []
var _slice_ids: Array[String] = []
var _current_author: String = ""
var _current_slice_id: String = ""
var _errors: Array[String] = []
var _loaded: bool = false


func _ready() -> void:
	reload_all()


func ensure_loaded() -> void:
	if not _loaded:
		reload_all()


func reload_all() -> void:
	_kinds.clear()
	_slices.clear()
	_slice_ids.clear()
	_errors.clear()
	var base_path := "res://" + BASE_CONTENT
	if ResourceLoader.exists(base_path):
		_load_slice(base_path, BASE_AUTHOR, BASE_AUTHOR + "/base_content", false)
	_discover_slices()
	_loaded = true


## Called by a slice inside register(). Returns false, and registers nothing, when the id is taken.
func add(kind: String, id: String, fields: Dictionary) -> bool:
	if _current_slice_id.is_empty():
		return _fail("JamRegistry.add may only be called from JamSlice.register")
	if kind.is_empty() or id.is_empty():
		return _fail("JamRegistry.add needs a kind and an id (slice %s)" % _current_slice_id)
	if not _kinds.has(kind):
		_kinds[kind] = {}
	var defs: Dictionary = _kinds[kind] as Dictionary
	if defs.has(id):
		var first: String = str((defs[id] as Dictionary).get("slice_id", "?"))
		return _fail("%s '%s' is registered by both %s and %s; ids must be unique" % [kind, id, first, _current_slice_id])
	var entry: Dictionary = fields.duplicate(true)
	entry["author"] = _current_author
	entry["slice_id"] = _current_slice_id
	defs[id] = entry
	return true


func get_kinds() -> Array[String]:
	var out: Array[String] = []
	for kind: Variant in _kinds.keys():
		out.append(str(kind))
	out.sort()
	return out


## Every definition of one kind: { id -> fields }.
func get_kind(kind: String) -> Dictionary:
	return (_kinds.get(kind, {}) as Dictionary).duplicate(true)


## One definition, or an empty Dictionary when there is none.
func get_def(kind: String, id: String) -> Dictionary:
	var defs: Dictionary = _kinds.get(kind, {}) as Dictionary
	return (defs.get(id, {}) as Dictionary).duplicate(true)


func get_slice_ids() -> Array[String]:
	return _slice_ids.duplicate()


## Tell every slice that something happened, for example emit_event("wave_start", {"wave": 3}).
## Each listener gets its own copy of the payload, so one slice cannot change what the next one sees.
func emit_event(event: String, payload: Dictionary = {}) -> void:
	for slice: JamSlice in _slices:
		slice.on_event(event, payload.duplicate(true))


## Problems found while loading slices. The ladder fails while this is not empty.
func get_errors() -> Array[String]:
	return _errors.duplicate()


func _fail(message: String) -> bool:
	_errors.append(message)
	push_error("JamRegistry: " + message)
	return false


## Everything registered, as { kind -> { id -> fields } }. The balance check reads this.
func dump() -> Dictionary:
	return _kinds.duplicate(true)


## Folders are listed through ResourceLoader, which also works inside an exported app (a phone build);
## DirAccess is the fallback for folders the engine has not imported.
func _sorted_dirs(path: String) -> Array[String]:
	var out: Array[String] = []
	for entry: String in ResourceLoader.list_directory(path):
		if entry.ends_with("/") and not entry.begins_with("."):
			out.append(entry.trim_suffix("/"))
	if out.is_empty():
		var dir := DirAccess.open(path)
		if dir != null:
			for sub: String in dir.get_directories():
				out.append(sub)
	out.sort()
	return out


func _discover_slices() -> void:
	var root_path := "res://" + SLICES_DIR
	for handle: String in _sorted_dirs(root_path):
		for idea: String in _sorted_dirs(root_path.path_join(handle)):
			var script_path := root_path.path_join(handle).path_join(idea).path_join(SLICE_ENTRY_FILE)
			if ResourceLoader.exists(script_path):
				_load_slice(script_path, handle, handle + "/" + idea)


## `listed` slices are the ones get_slice_ids() reports; the base content is not one of them.
func _load_slice(script_path: String, handle: String, slice_id: String, listed: bool = true) -> void:
	var script: GDScript = load(script_path) as GDScript
	if script == null or not script.can_instantiate():
		_fail("could not load " + script_path)
		return
	var instance: Variant = script.new()
	if not (instance is JamSlice):
		_fail("%s must extend JamSlice" % script_path)
		return
	var slice: JamSlice = instance as JamSlice
	_current_author = handle
	_current_slice_id = slice_id
	slice.register(self)
	_current_author = ""
	_current_slice_id = ""
	_slices.append(slice)
	if listed:
		_slice_ids.append(slice_id)
