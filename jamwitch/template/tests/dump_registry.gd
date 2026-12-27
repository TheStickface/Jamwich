extends SceneTree
## Headless dump of everything the slices registered, as one JSON line.
## `jamwitch ladder` reads it for the balance check. It fails when a slice did not load cleanly.


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	await process_frame
	var registry := root.get_node_or_null("JamRegistry")
	if registry == null:
		printerr("JAM_DUMP_FAIL: JamRegistry autoload missing")
		quit(1)
		return
	registry.call("ensure_loaded")
	var errors: Array = registry.call("get_errors") as Array
	if not errors.is_empty():
		for message: Variant in errors:
			printerr("JAM_DUMP_FAIL: " + str(message))
		quit(1)
		return
	print("JAM_REGISTRY_DUMP " + JSON.stringify(registry.call("dump")))
	quit(0)
