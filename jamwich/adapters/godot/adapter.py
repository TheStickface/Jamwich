"""The Godot engine adapter."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ...android import Check, Device, Tools
from ...config import Config
from ..base import Step, StepResult
from . import export, patterns, project_check, provision, runner, slice_copy

DUMP_MARKER = "JAM_REGISTRY_DUMP "
PARSE_MARKER = "JAMWICH_PARSE_OK"
PARSE_GATE = Path(__file__).with_name("parse_gate.gd")
SMOKE_TEST = "tests/smoke_test.gd"
DUMP_SCRIPT = "tests/dump_registry.gd"


class GodotAdapter:
    name = "godot"
    code_suffixes = patterns.CODE_SUFFIXES
    hard_patterns = patterns.HARD_PATTERNS
    soft_patterns = patterns.SOFT_PATTERNS

    def provision(self, cfg: Config) -> Path:
        return provision.install(cfg.engine_version)

    def exe(self, cfg: Config) -> Path:
        found = provision.find(cfg.engine_version)
        if found is None:
            raise RuntimeError(f"Godot {cfg.engine_version} is not installed. Run: jamwich provision")
        return found

    def play_args(self, device: Device) -> list[str]:
        """The game reads what follows `--` (core/mobile/jam_mobile.gd in the template)."""
        return ["--resolution", f"{device.width}x{device.height}", "--", "--jam-touch",
                "--jam-safe-area=" + ",".join(str(edge) for edge in device.insets)]

    def android_tools(self, cfg: Config) -> Tools:
        return export.tools(cfg.engine_version)

    def android_checks(self, cfg: Config, root: Path) -> list[Check]:
        return export.checks(cfg, root)

    def android_provision(self, cfg: Config) -> None:
        self.provision(cfg)
        export.install_templates(cfg.engine_version)

    def android_export(self, cfg: Config, root: Path, out: Path, tools: Tools) -> StepResult:
        return export.export(self.exe(cfg), root, out, tools)

    def content_ids(self, files: dict[str, str]) -> list[str]:
        return slice_copy.content_ids(files)

    def rename_slice(self, root: Path, files: dict[str, str], prefix: str) -> dict[str, str]:
        return slice_copy.rename(root, files, prefix)

    def needs_deps(self, path: str, line: str) -> bool:
        return bool(re.search(patterns.ADDON_REFERENCE, line))

    def file_warnings(self, path: str, added: list[str]) -> list[str]:
        if path != "project.godot":
            return []
        return [f"project.godot: new autoload/global `{ln.strip()[:100]}`" for ln in added
                if re.match(patterns.NEW_AUTOLOAD, ln)]

    def ladder_steps(self, cfg: Config, root: Path) -> list[Step]:
        def project() -> StepResult:
            fails = project_check.check(root)
            return StepResult(not fails, "\n".join(fails))

        def imports() -> StepResult:
            code, out = runner.run(self.exe(cfg), root, ["--import"], timeout=900)
            return StepResult(code == 0, out)

        def parse_gate() -> StepResult:
            code, out = runner.run(self.exe(cfg), root, ["--script", str(PARSE_GATE)])
            errors = runner.script_errors(out)
            return StepResult(code == 0 and PARSE_MARKER in out and not errors, out)

        def test(script: str, marker: str | None) -> StepResult:
            code, out = runner.run(self.exe(cfg), root, ["--script", f"res://{script}"])
            ok = code == 0 and not runner.script_errors(out) and (marker is None or marker in out)
            return StepResult(ok, out)

        steps = [Step("project check", project), Step("engine import", imports), Step("parse gate", parse_gate),
                 Step("smoke test", lambda: test(SMOKE_TEST, cfg.smoke_marker))]
        tests = root / "tests"
        for path in sorted(tests.glob("*_test.gd")) if tests.is_dir() else []:
            script = f"tests/{path.name}"
            if script != SMOKE_TEST:
                steps.append(Step(f"test {path.name}", lambda script=script: test(script, None)))
        return steps

    def registry_dump(self, cfg: Config, root: Path) -> tuple[StepResult, dict | None]:
        code, out = runner.run(self.exe(cfg), root, ["--script", f"res://{DUMP_SCRIPT}"])
        payload = runner.marker_payload(out, DUMP_MARKER.strip())
        if code != 0 or payload is None:
            return StepResult(False, out or "the registry dump printed nothing"), None
        try:
            content = json.loads(payload)
        except json.JSONDecodeError as exc:
            return StepResult(False, f"registry dump is not valid JSON: {exc}"), None
        if not isinstance(content, dict) or not all(isinstance(v, dict) for v in content.values()):
            return StepResult(False, "registry dump must be {kind: {id: fields}}"), None
        return StepResult(True, out), content
