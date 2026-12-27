extends SceneTree
## Loads every script and scene in the project and reports the ones that do not load.
## Run by `jamwitch ladder`; it lives in the tooling, not in the jam, so a PR cannot change it.

const SKIP_DIRS: Array[String] = [".godot", ".git", "addons"]


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	await process_frame
	var paths: Array[String] = []
	_collect("res://", paths)
	var bad: Array[String] = []
	for path: String in paths:
		var res: Resource = ResourceLoader.load(path)
		if res == null:
			bad.append(path)
		elif res is GDScript and not (res as GDScript).can_instantiate():
			bad.append(path)
	for path: String in bad:
		printerr("JAMWITCH_PARSE_FAIL " + path)
	if bad.is_empty():
		print("JAMWITCH_PARSE_OK " + str(paths.size()))
	quit(0 if bad.is_empty() else 1)


func _collect(dir_path: String, out: Array[String]) -> void:
	var dir := DirAccess.open(dir_path)
	# A folder with a .gdignore file is not part of the project, as in the editor.
	if dir == null or dir.file_exists(".gdignore"):
		return
	for sub: String in dir.get_directories():
		if not SKIP_DIRS.has(sub):
			_collect(dir_path.path_join(sub), out)
	for file: String in dir.get_files():
		if file.ends_with(".gd") or file.ends_with(".tscn"):
			out.append(dir_path.path_join(file))
