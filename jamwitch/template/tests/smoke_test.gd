extends SceneTree
## Headless end-to-end smoke test. Run by `jamwitch ladder`; it must print JAM_SMOKE_OK and exit 0.

const MARKER := "@@SMOKE_MARKER@@"


func _fail(reason: String) -> void:
	printerr("JAM_SMOKE_FAIL: ", reason)
	quit(1)


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	await process_frame

	var registry := root.get_node_or_null("JamRegistry")
	if registry == null:
		_fail("JamRegistry autoload missing")
		return
	registry.call("ensure_loaded")

	var slice_ids: Array = registry.call("get_slice_ids") as Array
	if not slice_ids.has("starter/hello"):
		_fail("starter/hello slice not discovered: " + str(slice_ids))
		return
	var hello: Dictionary = registry.call("get_def", "greeting", "hello") as Dictionary
	if hello.get("author", "") != "starter":
		_fail("greeting 'hello' missing or not stamped with its author: " + str(hello))
		return

	var main_packed: PackedScene = ResourceLoader.load("res://core/main.tscn") as PackedScene
	if main_packed == null:
		_fail("Could not load res://core/main.tscn")
		return
	var main_node: Node = main_packed.instantiate()
	root.add_child(main_node)
	await process_frame
	await process_frame
	main_node.queue_free()
	await process_frame

	print(MARKER)
	quit(0)
