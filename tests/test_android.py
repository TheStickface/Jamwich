"""The Android playtest build: settings, the generated export preset, finding the tools, devices, the export."""

from __future__ import annotations

import hashlib
import zipfile

import pytest

from jamwich import android, cli, scaffold
from jamwich.adapters.base import StepResult, get_adapter
from jamwich.adapters.godot import export, runner
from jamwich.config import ANDROID_PACKAGE, CONFIG_NAME, ConfigError, load, set_value
from jamwich.util import matches

VERSION = "4.8-stable"


def edit(jam, section: str, key: str, value: str) -> None:
    path = jam.root / CONFIG_NAME
    path.write_text(set_value(path.read_text(encoding="utf-8"), section, key, value), encoding="utf-8")


def fake_jdk(root, version: str = "21.0.5"):
    (root / "bin").mkdir(parents=True)
    for name in ("java", "keytool"):
        (root / "bin" / name).write_text("")
    (root / "release").write_text(f'IMPLEMENTOR="Test"\nJAVA_VERSION="{version}"\n')
    return root


def fake_sdk(root):
    for folder in ("platform-tools", "build-tools/36.1.0"):
        (root / folder).mkdir(parents=True)
    (root / "platform-tools/adb").write_text("")
    (root / "build-tools/36.1.0/apksigner.bat").write_text("")
    return root


def test_a_new_jam_has_an_android_build(jam):
    cfg = jam.cfg
    assert cfg.android and cfg.android_package == "com.host.testjam"
    assert cfg.android_archs == ["arm64-v8a", "x86_64"] and cfg.android_exclude == ["tests/*"]
    preset = (jam.root / "export_presets.cfg").read_text(encoding="utf-8")
    assert 'package/unique_name="com.host.testjam"' in preset and 'exclude_filter="tests/*"' in preset
    assert "architectures/arm64-v8a=true" in preset and "architectures/armeabi-v7a=false" in preset
    assert "@@" not in preset and "keystore" not in preset
    assert matches("export_presets.cfg", cfg.protected) and matches("export_presets.cfg", scaffold.GENERATED)
    assert "*.apk" in (jam.root / ".gitignore").read_text(encoding="utf-8")
    assert "import_etc2_astc=true" in (jam.root / "project.godot").read_text(encoding="utf-8")
    assert get_adapter(cfg.engine).android_checks(cfg, jam.root)[1:] == [
        ("export_presets.cfg has the Android preset", True, "the owner runs: jamwich render"),
        ("project.godot imports textures for phones", True,
         "add this line under [rendering] in project.godot: textures/vram_compression/import_etc2_astc=true")]


def test_the_preset_follows_the_settings(jam):
    edit(jam, "android", "package", '"org.pals.big_game"')
    edit(jam, "android", "architectures", '["arm64-v8a"]')
    edit(jam, "android", "include", '["*.json", "data/*.txt"]')
    scaffold.render(jam.cfg, scaffold.GENERATED)
    preset = (jam.root / "export_presets.cfg").read_text(encoding="utf-8")
    assert 'package/unique_name="org.pals.big_game"' in preset and 'include_filter="*.json,data/*.txt"' in preset
    assert "architectures/x86_64=false" in preset

    edit(jam, "android", "enabled", "false")
    scaffold.render(jam.cfg, scaffold.GENERATED)
    assert not (jam.root / "export_presets.cfg").exists()
    with pytest.raises(SystemExit, match="no Android build"):
        android.cmd_build(jam.cfg, None)


@pytest.mark.parametrize("key,value", [("package", '"My Game"'), ("package", '"game"'), ("package", '"com.1up.game"'),
                                       ("architectures", '["mips"]'), ("architectures", "[]"),
                                       ("exclude", '["a,b"]'), ("include", '["with space"]')])
def test_bad_android_settings_are_refused(jam, key, value):
    edit(jam, "android", key, value)
    with pytest.raises(ConfigError, match="android"):
        load(jam.root)


def test_a_jam_without_the_section_has_no_android_build(jam):
    path = jam.root / CONFIG_NAME
    text = path.read_text(encoding="utf-8")
    start, end = text.index("# The game as an Android app"), text.index("[inspector]")
    path.write_text(text[:start] + text[end:], encoding="utf-8")
    assert not jam.cfg.android
    assert "export_presets.cfg" not in scaffold.render(jam.cfg, scaffold.GENERATED)


@pytest.mark.parametrize("owner,name,want", [("TheHost", "Big Jam!", "com.thehost.bigjam"), ("", "Jam", "com.jam.jam"),
                                             ("4-ever", "2 Fast", "com.jam4ever.game2fast")])
def test_default_package(owner, name, want):
    assert scaffold.android_package(owner, name) == want
    assert ANDROID_PACKAGE.fullmatch(want)


def test_the_kit_ships_with_both_starters(tmp_path):
    for starter in ("blank", "arena"):
        root = scaffold.create(tmp_path / starter, name="Kit Jam", owner="host", starter=starter).root
        for name in ("jam_mobile", "jam_safe_area", "jam_touch_stick", "jam_touch_button", "jam_touch_controls"):
            assert (root / f"core/mobile/{name}.gd").is_file(), name
        assert (root / "tests/mobile_test.gd").is_file()
        assert "list_directory" in (root / "core/autoloads/jam_registry.gd").read_text(encoding="utf-8")
        assert "window/handheld/orientation=4" in (root / "project.godot").read_text(encoding="utf-8")
    main = (tmp_path / "arena/core/main.gd").read_text(encoding="utf-8")
    assert 'touch.add_stick(&"move_left"' in main and 'touch.add_button(&"dash"' in main


def test_finding_the_tools(tmp_path, monkeypatch):
    for name in ("JAVA_HOME", "ANDROID_HOME", "ANDROID_SDK_ROOT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(android.Path, "home", lambda: tmp_path / "nobody")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "nobody"))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "nobody"))
    old, new, sdk = fake_jdk(tmp_path / "jdk8", "1.8.0_391"), fake_jdk(tmp_path / "jdk21"), fake_sdk(tmp_path / "sdk")
    assert android.java_version(old) == 1 and android.java_version(new) == 21
    assert android.java_version(tmp_path / "missing") == 0
    assert android.find_java([old]) is None and android.find_java([old, new]) == new
    monkeypatch.setenv("JAVA_HOME", str(new))
    assert android.find_java() == new and android.find_java([old]) == new

    assert android.sdk_ok(sdk) and not android.sdk_ok(tmp_path / "jdk21")
    assert android.find_sdk() is None
    monkeypatch.setenv("ANDROID_SDK_ROOT", str(sdk))
    tools = android.Tools(android.find_java(), android.find_sdk())
    assert tools.sdk == sdk and tools.adb == sdk / "platform-tools/adb"
    env = tools.env()
    assert env["JAVA_HOME"] == str(new) and env["ANDROID_HOME"] == str(sdk)
    assert all(ok for _name, ok, _fix in android.tool_checks(tools))
    assert [ok for _name, ok, _fix in android.tool_checks(android.Tools(None, None))] == [False, False]


def test_godot_editor_settings_come_first(tmp_path, monkeypatch):
    monkeypatch.setattr(export, "settings_dir", lambda: tmp_path)
    jdk, sdk = fake_jdk(tmp_path / "jdk"), fake_sdk(tmp_path / "sdk")
    (tmp_path / "editor_settings-4.8.tres").write_text(
        f'[resource]\nexport/android/debug_keystore = "x"\nexport/android/java_sdk_path = "{jdk.as_posix()}"\n'
        f'export/android/android_sdk_path = "{sdk.as_posix()}"\n', encoding="utf-8")
    assert export.editor_paths(VERSION) == {"java_sdk_path": jdk, "android_sdk_path": sdk}
    assert export.tools(VERSION) == android.Tools(jdk, sdk)
    assert export.editor_paths("4.7-stable") == {}


def test_picking_a_device(monkeypatch):
    tools = android.Tools(None, None)
    seen = {"out": "List of devices attached\nemulator-5554\tdevice\nR58M\tunauthorized\n\n"}
    monkeypatch.setattr(android, "adb", lambda _tools, *args, serial="": (0, seen["out"]))
    assert android.devices(tools) == [("emulator-5554", "device"), ("R58M", "unauthorized")]
    assert android.pick_device(tools, "") == "emulator-5554" and android.pick_device(tools, "emulator-5554")
    with pytest.raises(SystemExit, match="not connected and ready"):
        android.pick_device(tools, "R58M")
    seen["out"] = "List of devices attached\nR58M\tunauthorized\n"
    with pytest.raises(SystemExit, match="allow USB debugging"):
        android.pick_device(tools, "")
    seen["out"] = "* daemon started successfully\nList of devices attached\n"
    with pytest.raises(SystemExit, match="Plug a phone in"):
        android.pick_device(tools, "")
    seen["out"] = "List of devices attached\na\tdevice\nb\tdevice\n"
    with pytest.raises(SystemExit, match="--device: a, b"):
        android.pick_device(tools, "")


def test_install_explains_a_signature_clash(jam, monkeypatch, tmp_path):
    monkeypatch.setattr(android, "pick_device", lambda _tools, serial, wait=0.0: "phone")
    monkeypatch.setattr(android, "adb", lambda _tools, *args, serial="": (
        1, "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures do not match]"))
    with pytest.raises(SystemExit, match="adb uninstall com.host.testjam"):
        android.install(jam.cfg, android.Tools(None, None), tmp_path / "x.apk", "")
    assert android.apk_path(jam.cfg) == jam.root / "build/android/test-jam.apk"


def templates_archive(path):
    with zipfile.ZipFile(path, "w") as bundle:
        for name in (*export.TEMPLATE_FILES, "windows_release_x86_64.exe"):
            bundle.writestr(f"templates/{name}", name)
    return path.read_bytes()


def test_templates_are_checked_then_unpacked(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(export, "data_dir", lambda: tmp_path / "godot")
    data = templates_archive(tmp_path / "t.zip")
    name = f"Godot_v{VERSION}_export_templates.tpz"

    def download(url, dest):
        assert url.endswith(f"/{VERSION}/{name}")
        dest.write_bytes(data)
        return hashlib.sha512(data).hexdigest()

    target = export.templates_dir(VERSION)
    assert target == tmp_path / "godot/export_templates/4.8.stable" and not export.templates_ready(VERSION)
    with pytest.raises(SystemExit, match="SHA-512"):
        export.install_templates(VERSION, lambda _url: f"{'0' * 128}  {name}\n".encode(), download)
    assert not export.templates_ready(VERSION) and not list(target.iterdir())

    sums = f"{hashlib.sha512(data).hexdigest()}  {name}\n".encode()
    assert export.install_templates(VERSION, lambda _url: sums, download) == target
    assert sorted(p.name for p in target.iterdir()) == sorted(export.TEMPLATE_FILES)
    assert export.templates_ready(VERSION)
    assert export.install_templates(VERSION, None, None) == target  # already there: nothing is fetched


def test_export_is_judged_by_the_file_not_the_exit_code(tmp_path, monkeypatch):
    out, calls = tmp_path / "game.apk", []
    log = ("[ 50% ] reimport\nERROR: Cannot export project with preset \"Android\" due to configuration errors:\n"
           "Unable to find Android SDK package 'build-tools/36.1.0'.\n\n   at: _fs_changed (editor/editor_node.cpp:1471)\n")

    def run(exe, project, args, timeout=0, env=None):
        calls.append((args, env))
        return 0, log

    monkeypatch.setattr(runner, "run", run)
    result = export.export(tmp_path / "godot", tmp_path, out, android.Tools(tmp_path / "jdk", None))
    assert not result.ok and "build-tools/36.1.0" in result.output
    assert "reimport" not in result.output and "at: " not in result.output
    assert calls[0][0] == ["--export-debug", "Android", str(out)] and calls[0][1]["JAVA_HOME"] == str(tmp_path / "jdk")

    def run_ok(exe, project, args, timeout=0, env=None):
        out.write_bytes(b"apk")
        return 0, "[ DONE ] export"

    monkeypatch.setattr(runner, "run", run_ok)
    assert export.export(tmp_path / "godot", tmp_path, out, android.Tools(None, None)).ok and out.is_file()


def test_build_stops_before_the_engine_when_something_is_missing(jam, monkeypatch):
    adapter = get_adapter(jam.cfg.engine)
    monkeypatch.setattr(type(adapter), "android_provision", lambda self, cfg: None)
    monkeypatch.setattr(type(adapter), "android_export",
                        lambda self, cfg, root, out, tools: pytest.fail("the export must not run"))
    monkeypatch.setattr(export, "templates_ready", lambda version: True)
    with pytest.raises(SystemExit, match="a JDK, version 17 or newer"):
        android.build(jam.cfg, android.Tools(None, None))

    monkeypatch.setattr(android, "tool_checks", lambda tools: [])
    monkeypatch.setattr(type(adapter), "android_export",
                        lambda self, cfg, root, out, tools: StepResult(False, "ERROR: no luck"))
    with pytest.raises(SystemExit, match="no luck"):
        android.build(jam.cfg, android.Tools(None, None))


def test_play_can_imitate_a_device(jam, monkeypatch):
    runs = []
    monkeypatch.setattr(cli, "engine_run", lambda cfg, extra: runs.append(extra) or 0)
    monkeypatch.chdir(jam.root)
    assert cli.main(["play", "--device", "phone"]) == 0 and cli.main(["play"]) == 0
    assert runs[1] == ["--resolution", "1200x540", "--", "--jam-touch", "--jam-safe-area=44,0,24,0"] and runs[3] == []
    mobile = (jam.root / "core/mobile/jam_mobile.gd").read_text(encoding="utf-8")
    assert '"--jam-touch"' in mobile and '"--jam-safe-area="' in mobile
