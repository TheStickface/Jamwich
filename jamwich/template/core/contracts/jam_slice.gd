class_name JamSlice
extends RefCounted
## Base contract for a slice at @@SLICES@@/<handle>/<idea>/slice.gd.
## Override what you need. JamRegistry finds the file by its folder, so nothing in core/ names a slice.


## Register this slice's content: call registry.add(kind, id, fields) once for each definition.
func register(_registry: Node) -> void:
	pass


## Called for every event the game sends with JamRegistry.emit_event(event, payload).
func on_event(_event: String, _payload: Dictionary) -> void:
	pass
