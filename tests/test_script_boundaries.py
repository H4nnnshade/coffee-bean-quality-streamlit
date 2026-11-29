"""Boundary tests for scripts/: measurement tools, never application modules.

Spec: ARCHITECTURE.md 20.11.14 "Batas alat ukur" (paragraph beside the 6k bound).
Two teeth, both dataset-free:

1. No runtime module may import `scripts` -- the tools are not importable API.
2. `scripts/rss_probe_app.py` is fail-closed: without PROBE_OUT / PROBE_SAMPLE it
   dies before rendering anything, so it can never become a second entrypoint.

Tooth 1 runs four independent detectors on purpose. A single detector is a
narrowing, not an improvement: AST alone is blind to `importlib.import_module`
and `__import__`; a grep alone is blind to import shape and drowns in prose.
Each layer covers a shape the others miss:

    L1  ast.Import / ast.ImportFrom            static imports
    L2  __import__ / importlib.import_module   dynamic imports with a literal
    L3  every string constant, joined          "scr" + "ipts.x" concatenation
    L4  raw source regex                       anything L1-L3 cannot parse

`config.py` is scanned as a runtime module: `services/feature_extractor.py:10`
and `services/model_loader.py:14` both import it, so an `import scripts` there
executes in the running application.

Scope note (documented bound, not a gap): tooth 2 runs the probe with
`[sys.executable, rss_probe_app.py]`, not `streamlit run`. Under `streamlit run`
the same `PROBE_OUT` lookup at `:39` dies after `set_page_config` at `:37`, so no
application is ever rendered either way. No new tooth is needed for that.
"""

import ast
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Every Python module reachable from the running application. Root-level files
# are globbed rather than listed, so a new top-level module is scanned by default
# instead of silently escaping the check.
RUNTIME_DIRS = ("ui", "core", "services")
SKIP_DIRS = {"__pycache__", "tests", "scripts", "bench", ".venv", ".git", "pages"}

TARGET_ROOT = "scripts"
TARGET_PREFIX = TARGET_ROOT + "."

PROBE_APP = REPO_ROOT / "scripts" / "rss_probe_app.py"

_DYNAMIC_IMPORTERS = {"__import__", "import_module"}
_IMPORT_CALL_RE = re.compile(
    r"^\s*(?:from\s+%s\b|import\s+%s\b)" % (TARGET_ROOT, TARGET_ROOT)
)


def _runtime_sources():
    """All runtime .py files: root-level modules plus the app packages."""
    for path in sorted(REPO_ROOT.glob("*.py")):
        yield path
    for dirname in RUNTIME_DIRS:
        root = REPO_ROOT / dirname
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            if SKIP_DIRS & set(path.relative_to(REPO_ROOT).parts):
                continue
            yield path


def _static_roots(tree):
    """L1 -- static import statements."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            # `from . import x` has module=None; a relative import cannot reach
            # scripts/ from the runtime packages, so it is not a leak.
            if node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    return names


def _call_name(func):
    """`importlib.import_module` -> 'import_module', `__import__` -> '__import__'."""
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _dynamic_targets(tree):
    """L2 -- dynamic imports whose argument is a literal string."""
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        if _call_name(node.func) not in _DYNAMIC_IMPORTERS:
            continue
        arg = node.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            hits.append(arg.value)
        elif isinstance(arg, ast.JoinedStr):
            hits.append("".join(
                part.value for part in arg.values
                if isinstance(part, ast.Constant) and isinstance(part.value, str)
            ))
    return hits


def _joined_strings(tree):
    """L3 -- concatenate every string constant so `"scr" + "ipts.x"` is visible."""
    parts = [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    return "".join(parts)


def _imports_scripts(path):
    """Return a list of (layer, detail) hits for one source file. Empty = clean."""
    text = path.read_text(encoding="utf-8")
    hits = []

    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError:
        # An unparseable runtime module is its own defect; fall back to L4 only.
        tree = None

    if tree is not None:
        if TARGET_ROOT in _static_roots(tree):
            hits.append(("L1-static", TARGET_ROOT))
        for target in _dynamic_targets(tree):
            if target.split(".")[0] == TARGET_ROOT:
                hits.append(("L2-dynamic", target))
        if TARGET_PREFIX in _joined_strings(tree):
            hits.append(("L3-strings", TARGET_PREFIX))

    # L4 -- raw text, ignores AST entirely. Prose that mentions `scripts/` is a
    # comment, not an import, so only import-shaped lines count.
    for line_no, line in enumerate(text.splitlines(), start=1):
        if _IMPORT_CALL_RE.match(line):
            hits.append(("L4-raw", "line %d" % line_no))

    return hits


class TestScriptBoundaries(unittest.TestCase):
    def test_runtime_modules_never_import_scripts(self):
        """scripts/ is tooling. A runtime import would make it application code."""
        offenders = []
        scanned = 0
        for path in _runtime_sources():
            scanned += 1
            hits = _imports_scripts(path)
            if hits:
                rel = path.relative_to(REPO_ROOT)
                offenders.append(
                    "%s via %s" % (rel, ", ".join("%s(%s)" % h for h in hits))
                )
        self.assertGreater(
            scanned, 0, "no runtime modules scanned; the glob is broken"
        )
        self.assertEqual(
            offenders,
            [],
            "runtime module(s) import scripts/: %s" % (offenders,),
        )

    def test_config_py_is_scanned(self):
        """Guard the guard: config.py is imported by two services, so it counts."""
        scanned = {p.name for p in _runtime_sources()}
        self.assertIn(
            "config.py",
            scanned,
            "config.py missing from the scanned set; services import it at runtime",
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
