"""GDScript and Godot project patterns for the PR gates: (regex, reason) on each line a PR adds."""

from __future__ import annotations

CODE_SUFFIXES = (".gd", ".tscn", ".tres", ".cs", ".gdshader", ".cfg", ".godot")

# Automatic fail.
HARD_PATTERNS = [
    (r"\bOS\.(execute|execute_with_pipe|create_process|create_instance|shell_open|shell_show_in_file_manager|kill)\b",
     "spawns processes / opens things outside the game"),
    (r"\b(HTTPRequest|HTTPClient|WebSocketPeer|StreamPeerTCP|TCPServer|UDPServer|PacketPeerUDP|ENetMultiplayerPeer|"
     r"ENetConnection|WebRTC\w*|JavaScriptBridge)\b", "network / external access"),
    (r"\bOS\.(get_environment|has_environment|get_unique_id|get_user_data_dir|get_system_dir|get_processor_name|"
     r"get_model_name|get_cmdline_args|get_cmdline_user_args)\b|\bIP\.\w+",
     "reads machine / user identity or launch flags (per-player backdoor vector)"),
    (r"\b(GDExtension\w*|load_extension)\b", "native extension loading"),
]

# Flagged for the reviewer.
SOFT_PATTERNS = [
    (r"\bOS\.(is_debug_build|has_feature)\b|\bEngineDebugger\b", "debug-build conditional"),
    (r"\bInput\.is_(physical_)?key_pressed\b|\bInputEventKey\b|\bKEY_[A-Z0-9_]+\b|\bInputMap\.",
     "new raw key handling (hidden key-combo vector)"),
    (r"\bEngine\.time_scale\b", "time scale change"),
    (r"\b(Expression\.new|GDScript\.new|set_script|source_code)\b|\bload\(\s*[^\"')]", "dynamic code / non-literal load"),
    (r"\bFileAccess\.open\w*\(|\bDirAccess\.\w*(remove|rename|copy|make_dir)\w*|\bConfigFile\b|\bResourceSaver\b|\"user://",
     "file writes / save data access"),
]

ADDON_REFERENCE = r"res://addons/|^\[editor_plugins\]|enabled=PackedStringArray"
NEW_AUTOLOAD = r"\s*\w+=\"\*?res://"
