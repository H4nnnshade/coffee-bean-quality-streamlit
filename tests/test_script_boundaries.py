"""Boundary tests for scripts/: measurement tools, never application modules.

Spec: ARCHITECTURE.md 20.11.14 "Batas alat ukur" (paragraph beside the 6k bound).
Two teeth, both dataset-free:

1. No runtime module may import `scripts` -- the tools are not importable API.
2. `scripts/rss_probe_app.py` is fail-closed: without PROBE_OUT / PROBE_SAMPLE it
   dies before rendering anything, so it can never become a second entrypoint.

Without these two asserts the paragraph is only prose.
"""

import ast
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Directories that make up the running application. `scripts/` is deliberately
# absent: the tools may not be reachable from any of them.
RUNTIME_DIRS = ("ui", "core", "services")
RUNTIME_FILES = ("app.py",)

PROBE_APP = REPO_ROOT / "scripts" / "rss_probe_app.py"


def _runtime_sources():
    for name in RUNTIME_FILES:
        path = REPO_ROOT / name
        if path.is_file():
            yield path
    for dirname in RUNTIME_DIRS:
        root = REPO_ROOT / dirname
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            yield path


def _imported_roots(tree):
    """Top-level module names touched by any import form in one AST."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            # `from . import x` has module=None; relative imports cannot reach
            # scripts/ from the runtime packages, so they are not a leak.
            if node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    return names


class TestScriptBoundaries(unittest.TestCase):
    def test_runtime_modules_never_import_scripts(self):
        """scripts/ is tooling. A runtime import would make it application code."""
        offenders = []
        for path in _runtime_sources():
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except SyntaxError as exc:  # pragma: no cover - broken tree is its own bug
                self.fail("cannot parse %s: %s" % (path, exc))
            if "scripts" in _imported_roots(tree):
                offenders.append(str(path.relative_to(REPO_ROOT)))
        self.assertEqual(
            offenders,
            [],
            "runtime module(s) import scripts/: %s" % (offenders,),
        )

    def test_probe_app_fails_closed_without_env(self):
        """No PROBE_OUT/PROBE_SAMPLE -> non-zero exit, message names the env var."""
        self.assertTrue(PROBE_APP.is_file(), "probe app missing: %s" % PROBE_APP)

        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("PROBE_")
        }
        proc = subprocess.run(
            [sys.executable, str(PROBE_APP)],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        stderr = proc.stderr.decode("utf-8", "replace")
        self.assertNotEqual(
            proc.returncode,
            0,
            "probe app exited 0 without PROBE_* env; it is not fail-closed",
        )
        self.assertIn(
            "PROBE_",
            stderr,
            "expected a PROBE_ env name in stderr, got: %r" % stderr[-400:],
        )


if __name__ == "__main__":
    unittest.main()
