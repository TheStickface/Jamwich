"""`jamwich android`: build the game as an Android app and put it on a phone for playtesting.

The engine adapter makes the app; this module finds the Android tools on this computer (a JDK and the Android
SDK), talks to devices through adb and names the screen shapes `jamwich play --device` can imitate. Nothing
here runs on GitHub, and the app is a debug build for testers, not a store release.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .adapters.base import get_adapter
from .config import Config

MIN_JAVA = 17
ADB_RESTART_WAIT = 30.0  # the engine's export can restart adb, which then needs a moment to see devices again
APK_DIR = "build/android"  # inside the jam; build/ is ignored by git
Check = tuple[str, bool, str]  # (what is needed, whether it is there, how to fix it)


@dataclass(frozen=True)
class Device:
    """A screen to imitate on a desktop: window size, and the edges a notch or rounded corner covers."""
    width: int
    height: int
    insets: tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, right, bottom, in window pixels
    about: str = ""


DEVICES = {
    "phone": Device(1200, 540, (44, 0, 24, 0), "a tall phone held sideways, camera notch on the left"),
    "phone-portrait": Device(540, 1200, (0, 44, 0, 24), "the same phone held upright"),
    "tablet": Device(1280, 800, (0, 24, 0, 0), "a 16:10 tablet"),
    "fold": Device(1004, 968, (0, 40, 0, 24), "an unfolded foldable, nearly square"),
}


@dataclass
class Tools:
    """Where the Android tools are. A missing one is None."""
    java_home: Path | None
    sdk: Path | None

    @property
    def adb(self) -> Path | None:
        return _program(self.sdk / "platform-tools", "adb") if self.sdk else None

    def env(self) -> dict[str, str]:
        """Environment for a program that looks the tools up itself."""
        out = dict(os.environ)
        if self.java_home:
            out["JAVA_HOME"] = str(self.java_home)
        if self.sdk:
            out["ANDROID_HOME"] = str(self.sdk)
        return out


def _program(folder: Path, name: str) -> Path | None:
    return next((p for p in (folder / name, folder / f"{name}.exe", folder / f"{name}.bat") if p.is_file()), None)


def java_version(home: Path) -> int:
    """The major Java version of a JDK folder, or 0 when it is not a JDK that can sign an app."""
    if not _program(home / "bin", "java") or not _program(home / "bin", "keytool"):
        return 0
    try:
        found = re.search(r'JAVA_VERSION="(\d+)', (home / "release").read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return 0
    return int(found.group(1)) if found else 0


def sdk_ok(sdk: Path) -> bool:
    """True for an Android SDK folder that can sign and install an app."""
    tools = sdk / "build-tools"
    signer = any(_program(v, "apksigner") for v in tools.iterdir()) if tools.is_dir() else False
    return signer and _program(sdk / "platform-tools", "adb") is not None


def _places(env_names: tuple[str, ...], fixed: list[Path]) -> list[Path]:
    named = [Path(os.environ[n]) for n in env_names if os.environ.get(n)]
    return [p for p in (*named, *fixed) if p.is_dir()]


def find_java(first: list[Path] | None = None) -> Path | None:
    """A JDK new enough to sign an app: `first`, JAVA_HOME, then the one that comes with Android Studio."""
    home, local = Path.home(), Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    studio = [local / "Android/Android Studio/jbr", Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home"),
              Path("/opt/android-studio/jbr"), home / "android-studio/jbr"]
    return next((p for p in (*(first or []), *_places(("JAVA_HOME",), studio)) if java_version(p) >= MIN_JAVA), None)


def find_sdk(first: list[Path] | None = None) -> Path | None:
    """An Android SDK: `first`, ANDROID_HOME or ANDROID_SDK_ROOT, then where Android Studio puts it."""
    home = Path.home()
    usual = [Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local")) / "Android/Sdk",
             home / "Library/Android/sdk", home / "Android/Sdk"]
    return next((p for p in (*(first or []), *_places(("ANDROID_HOME", "ANDROID_SDK_ROOT"), usual)) if sdk_ok(p)), None)


def tool_checks(tools: Tools) -> list[Check]:
    return [
        (f"a JDK, version {MIN_JAVA} or newer" + (f" ({tools.java_home})" if tools.java_home else ""),
         tools.java_home is not None,
         "install Android Studio, or a JDK from adoptium.net and set JAVA_HOME to its folder"),
        ("the Android SDK with platform-tools and build-tools" + (f" ({tools.sdk})" if tools.sdk else ""),
         tools.sdk is not None,
         "install Android Studio and open it once, or set ANDROID_HOME to an SDK that has both"),
    ]


def apk_path(cfg: Config) -> Path:
    name = re.sub(r"[^a-z0-9]+", "-", cfg.name.lower()).strip("-") or "game"
    return cfg.root / APK_DIR / f"{name}.apk"


def need_enabled(cfg: Config) -> None:
    if not cfg.android:
        raise SystemExit("This jam has no Android build. The owner switches it on in jamwich.toml:\n\n"
                         '[android]\nenabled = true\npackage = "com.yourname.yourgame"\n\n'
                         "and then runs: jamwich render")


def adb(tools: Tools, *args: str, serial: str = "") -> tuple[int, str]:
    if tools.adb is None:
        raise SystemExit("adb was not found. Run: jamwich android doctor")
    cmd = [str(tools.adb), *(["-s", serial] if serial else []), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def devices(tools: Tools) -> list[tuple[str, str]]:
    """(serial, state) of every phone and emulator adb can see. Only the state `device` is ready."""
    _code, out = adb(tools, "devices")
    rows = [line.split() for line in out.splitlines()[1:]]
    return [(row[0], row[1]) for row in rows if len(row) >= 2 and not row[0].startswith("*")]


def pick_device(tools: Tools, serial: str, wait: float = 0.0) -> str:
    """The device to use. `wait` gives adb seconds to find devices again after something restarted it."""
    deadline = time.monotonic() + wait
    while True:
        found = devices(tools)
        ready = [name for name, state in found if state == "device"]
        if (serial in ready if serial else ready) or time.monotonic() >= deadline:
            break
        time.sleep(1.0)
    if serial:
        if serial not in ready:
            raise SystemExit(f"{serial} is not connected and ready. adb sees: {found or 'nothing'}")
        return serial
    if len(ready) == 1:
        return ready[0]
    if not ready:
        waiting = [name for name, state in found if state == "unauthorized"]
        hint = ("Unlock the phone and allow USB debugging on its screen." if waiting else
                "Plug a phone in with USB debugging switched on (Settings, Developer options), or start an emulator.")
        raise SystemExit(f"No Android device is ready. {hint}")
    raise SystemExit(f"More than one device is connected; pick one with --device: {', '.join(ready)}")


def build(cfg: Config, tools: Tools) -> Path:
    """Make the debug app from this checkout. Returns the .apk; stops with the engine's own words on failure."""
    adapter = get_adapter(cfg.engine)
    adapter.android_provision(cfg)
    missing = [f"- {name}: {fix}" for name, ok, fix in (*tool_checks(tools), *adapter.android_checks(cfg, cfg.root))
               if not ok]
    if missing:
        raise SystemExit("The Android build cannot start:\n" + "\n".join(missing))
    out = apk_path(cfg)
    out.parent.mkdir(parents=True, exist_ok=True)
    print(f"Building {cfg.name} for Android...")
    result = adapter.android_export(cfg, cfg.root, out, tools)
    if not result.ok:
        raise SystemExit(f"{result.output.strip()}\n\nThe Android build failed.")
    print(f"Built {out} ({out.stat().st_size / 1e6:.0f} MB)")
    return out


def install(cfg: Config, tools: Tools, apk: Path, serial: str, wait: float = 0.0) -> str:
    target = pick_device(tools, serial, wait)
    print(f"Installing on {target}...")
    code, out = adb(tools, "install", "-r", str(apk), serial=target)
    if code != 0 or "Success" not in out:
        hint = ("\nAn app with the same name but another signature is on the device (built on another computer). "
                f"Remove it first: adb uninstall {cfg.android_package}") if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in out else ""
        raise SystemExit(f"{out.strip()}\n\nThe install failed.{hint}")
    return target


def launch(cfg: Config, tools: Tools, serial: str) -> None:
    code, out = adb(tools, "shell", "monkey", "-p", cfg.android_package, "-c", "android.intent.category.LAUNCHER", "1",
                    serial=serial)
    if code != 0 or "No activities found" in out:
        raise SystemExit(f"{out.strip()}\n\nThe app is installed but did not start.")
    print(f"Started {cfg.name} on {serial}.")


def cmd_doctor(cfg: Config, _args: argparse.Namespace) -> int:
    need_enabled(cfg)
    adapter = get_adapter(cfg.engine)
    tools = adapter.android_tools(cfg)
    checks = [*tool_checks(tools), *adapter.android_checks(cfg, cfg.root)]
    blocking = [name for name, ok, _fix in checks if not ok]
    if tools.adb:
        ready = [name for name, state in devices(tools) if state == "device"]
        checks.append((f"a phone or emulator is connected ({', '.join(ready) or 'none'})", bool(ready),
                       "plug a phone in with USB debugging on; only needed for `install` and `run`"))
    for name, ok, fix in checks:
        print(f"[{'OK' if ok else '--'}] {name}" + ("" if ok else f"\n       {fix}"))
    print("\nReady to build: jamwich android build" if not blocking else f"\n{len(blocking)} thing(s) to fix before a build.")
    return 1 if blocking else 0


def cmd_build(cfg: Config, _args: argparse.Namespace) -> int:
    need_enabled(cfg)
    build(cfg, get_adapter(cfg.engine).android_tools(cfg))
    print("Put it on a connected phone with: jamwich android install")
    return 0


def cmd_install(cfg: Config, args: argparse.Namespace) -> int:
    need_enabled(cfg)
    tools = get_adapter(cfg.engine).android_tools(cfg)
    apk = apk_path(cfg)
    if not apk.is_file():
        raise SystemExit(f"There is no build yet ({apk}). Run: jamwich android build")
    install(cfg, tools, apk, args.device)
    print(f"Installed. Find {cfg.name} among the phone's apps, or start it with: jamwich android run")
    return 0


def cmd_run(cfg: Config, args: argparse.Namespace) -> int:
    need_enabled(cfg)
    tools = get_adapter(cfg.engine).android_tools(cfg)
    target = pick_device(tools, args.device)  # before the build, so a missing phone is reported at once
    apk = build(cfg, tools)
    launch(cfg, tools, install(cfg, tools, apk, target, wait=ADB_RESTART_WAIT))
    return 0


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("android", help="build the game as an Android app and put it on a phone")
    actions = parser.add_subparsers(dest="android_cmd", required=True)
    actions.add_parser("doctor", help="check what an Android build needs on this computer").set_defaults(fn=cmd_doctor)
    actions.add_parser("build", help=f"make the app, in {APK_DIR}/").set_defaults(fn=cmd_build)
    for name, fn, text in (("install", cmd_install, "put the last build on a connected phone or emulator"),
                           ("run", cmd_run, "build, install and start the game on a connected phone or emulator")):
        action = actions.add_parser(name, help=text)
        action.add_argument("--device", default="", help="the adb serial, when more than one device is connected")
        action.set_defaults(fn=fn)

