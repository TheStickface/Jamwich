extends JamSlice
## The reference slice. Copy this folder to @@SLICES@@/<your handle>/<your idea>/ to start your own.
## The smoke test depends on it, so leave it in place.


func register(registry: Node) -> void:
	registry.call("add", "greeting", "hello", {
		"text": "Hello from the starter slice!",
		"volume": 3,
	})
