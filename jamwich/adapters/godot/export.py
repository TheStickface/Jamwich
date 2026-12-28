"""Build a Godot project as an Android app: the export templates, Godot's own tool settings, the export run.

The templates go where Godot itself keeps them, so the editor's one-click deploy can use them too. They come
from the same release, and are checked against the same SHA-512 list, as the engine build.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from ...android import Check, Tools, find_java, find_sdk
from ...config import Config
from ..base import StepResult
from . import project_check, provision, runner

PRESET = "Android"
PRESET_FILE = "export_presets.cfg"
TEXTURE_SETTING = "textures/vram_compression/import_etc2_astc"
TEMPLATE_FILES = ("android_debug.apk", "android_release.apk", "version.txt")  # all a non-Gradle build reads
EXPORT_TIMEOUT = 1800
CHUNK = 1 << 20

Download = Callable[[str, Path], str]  # (url, file to write) -> SHA-512 of what was written


def data_dir() -> Path:
    """Godot's per-user folder, where it looks for export templates and editor settings."""
    if sys.platform.startswith("win"):
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming") / "Godot"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Godot"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "godot"


def settings_dir() -> Path:
    if sys.platform.startswith("linux"):
        return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "godot"
    return data_dir()


def templates_dir(version: str) -> Path:
    return data_dir() / "export_templates" / version.replace("-", ".")


def templates_ready(version: str) -> bool:
    return (templates_dir(version) / "android_debug.apk").is_file()


def http_download(url: str, dest: Path) -> str:
    """Write a large file to disk a piece at a time and return its SHA-512."""
    digest = hashlib.sha512()
    request = urllib.request.Request(url, headers={"User-Agent": "jamwich"})
    with urllib.request.urlopen(request, timeout=300) as rsp, dest.open("wb") as out:
        total, done, shown = int(rsp.headers.get("Content-Length") or 0), 0, -1
        while piece := rsp.read(CHUNK):
            out.write(piece)
            digest.update(piece)
            done += len(piece)
            if total and done * 10 // total != shown:
                shown = done * 10 // total
                print(f"  {shown * 10}%", flush=True)
    return digest.hexdigest()


def install_templates(version: str, fetch: provision.Fetch = provision.http_fetch,
                      download: Download = http_download) -> Path:
    """Put the Android export templates of this Godot version in place, unless they are there already."""
    target = templates_dir(version)
    if templates_ready(version):
        return target
    base = f"{provision.RELEASES}/{version}"
    name = f"Godot_v{version}_export_templates.tpz"
    sums = fetch(f"{base}/{provision.SUMS_FILE}").decode("utf-8", "replace")
    name, want = provision.pick_asset(sums, [name])
    print(f"Downloading the Godot {version} export templates ({name}, about 1.3 GB). This happens once...")
    target.mkdir(parents=True, exist_ok=True)
    archive = target / (name + ".part")
    try:
        if download(f"{base}/{name}", archive) != want:
            raise SystemExit(f"{name} failed its SHA-512 check; nothing was installed.")
        with zipfile.ZipFile(archive) as bundle:
            for wanted in TEMPLATE_FILES:
                with bundle.open(f"templates/{wanted}") as src, (target / wanted).open("wb") as out:
                    while piece := src.read(CHUNK):
                        out.write(piece)
    except KeyError as exc:
        raise SystemExit(f"{name} does not hold the Android templates: {exc}") from exc
    finally:
        archive.unlink(missing_ok=True)
    print(f"Installed the Android export templates in {target}")
    return target


def editor_paths(version: str) -> dict[str, Path]:
    """The JDK and SDK folders set in Godot's own editor settings; Godot prefers them to anything else."""
    minor = ".".join(version.split("-")[0].split(".")[:2])
    try:
        text = (settings_dir() / f"editor_settings-{minor}.tres").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    found = dict(re.findall(r'(?m)^export/android/(java_sdk_path|android_sdk_path) = "([^"]+)"', text))
    return {key: Path(value) for key, value in found.items()}


def tools(version: str) -> Tools:
    """The tools Godot will use: its editor settings when they point somewhere, else what this computer has."""
    paths = editor_paths(version)
    return Tools(find_java([paths["java_sdk_path"]] if "java_sdk_path" in paths else None),
                 find_sdk([paths["android_sdk_path"]] if "android_sdk_path" in paths else None))


def checks(cfg: Config, root: Path) -> list[Check]:
    project = root / "project.godot"
    text = project.read_text(encoding="utf-8", errors="replace") if project.is_file() else ""
    rendering = project_check.read_project(text).get("rendering", {})
    return [
        (f"the Godot {cfg.engine_version} Android export templates", templates_ready(cfg.engine_version),
         "run: jamwich android build (it downloads them once, about 1.3 GB)"),
        (f"{PRESET_FILE} has the Android preset", f'platform="{PRESET}"' in _read(root / PRESET_FILE),
         "the owner runs: jamwich render"),
        ("project.godot imports textures for phones", rendering.get(TEXTURE_SETTING) == "true",
         f"add this line under [rendering] in project.godot: {TEXTURE_SETTING}=true"),
    ]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def export(exe: Path, root: Path, out: Path, found: Tools) -> StepResult:
    """Run the export. Godot exits with 0 even when it fails, so the result is judged by the file and the output."""
    out.unlink(missing_ok=True)
    code, text = runner.run(exe, root, ["--export-debug", PRESET, str(out)], timeout=EXPORT_TIMEOUT, env=found.env())
    if code == 0 and out.is_file() and out.stat().st_size > 0 and not runner.script_errors(text):
        return StepResult(True, text)
    out.unlink(missing_ok=True)
    return StepResult(False, failure(text))


def failure(text: str) -> str:
    """The lines of an export log that say what went wrong, without the progress output around them."""
    lines = [re.sub(r"\x1b\[[0-9;]*m", "", ln).rstrip() for ln in text.splitlines()]
    start = next((i for i, ln in enumerate(lines) if ln.startswith("ERROR") or "SCRIPT ERROR" in ln), None)
    kept = lines[start:] if start is not None else lines[-15:]
    return "\n".join(ln for ln in kept if ln.strip() and not ln.lstrip().startswith("at: "))
