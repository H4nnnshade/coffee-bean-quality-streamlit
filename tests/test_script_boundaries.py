"""Boundary tests for scripts/: measurement tools, never application modules.

Spec: ARCHITECTURE.md 20.11.14 "Batas alat ukur" (paragraph beside the 6k bound).
Two teeth, both dataset-free:

1. No runtime module may import `scripts` -- the tools are not importable API.
2. `scripts/rss_probe_app.py` is fail-closed **per variable**: with PROBE_SAMPLE
   supplied it must die naming PROBE_OUT; with PROBE_OUT supplied it must die
   naming PROBE_SAMPLE. One run with both env vars stripped proves neither.

Tooth 1 runs four independent detectors on purpose. A single detector is a
narrowing, not an improvement: AST alone is blind to `importlib.import_module`
and `__import__`; a grep alone is blind to import shape and drowns in prose.
Each layer covers a shape the others miss:

    L1  ast.Import / ast.ImportFrom            static imports
    L2  __import__ / importlib.import_module   dynamic imports with a literal
    L3  string constants, docstrings excluded  "scr" + "ipts.x" concatenation
    L4  raw source regex, outside strings      anything L1-L3 cannot parse

Docstrings are excluded from L3 and L4 on purpose. A runtime module that says
"see scripts/bench_fanout.py for how this was measured" is documentation, not a
dependency; flagging it would make the paragraph at ARCHITECTURE.md:1550 punish
the very reference it asks people to write. Comments are excluded from L4 for
the same reason.

Reference convention that keeps L3 quiet: write tool paths in slash form
(`scripts/bench_fanout.py`), never module form (`scripts.bench_fanout`) inside a
live string. L3 matches the dot form only, so documentation in slash form is
green while a real dotted import target is red.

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
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Directories that are not application runtime, matched against the FIRST path
# segment of a repo-relative path only. Everything else -- root modules and any
# package directory, however deep -- is scanned, so new code is covered by
# default instead of silently escaping the check.
#
# `pages` is deliberately NOT here. Streamlit executes `pages/*.py` per
# navigation inside the app process, so root-level multipage code IS runtime and
# must be scanned; skipping it was a wrong-category entry, not a courtesy to
# multipage. Allowing multipage only needs the directory to be permitted to
# exist, not exempted from the import scan. Probe MUT-ROOT (pages/_probe.py with
# `import scripts.bench_fanout`) was GREEN on aa56d05 for exactly this reason.
SKIP_DIRS = {"__pycache__", "tests", "scripts", "bench", ".venv", ".git"}


def _is_scanned(rel):
    """True when a repo-relative path is application runtime.

    Anchoring to the first segment is the fix for a hole in the predicate
    itself: any-depth matching skipped `ui/pages/x.py`, `ui/bench/x.py` and
    `core/tests/x.py` because a runtime package happened to contain a directory
    named like a top-level skip entry (probe MUT-NESTED, green on 09d8e71).
    Root `pages/` is scanned too: Streamlit runs `pages/*.py` per navigation in
    the app process, so exempting it would put executed code outside the check.
    """
    parts = rel.parts
    return bool(parts) and parts[0] not in SKIP_DIRS

TARGET_ROOT = "scripts"
TARGET_PREFIX = TARGET_ROOT + "."

PROBE_APP = REPO_ROOT / "scripts" / "rss_probe_app.py"

# Tooth 3 cross-checks disk against the spec paragraph. Scoped to the paragraph
# on purpose: `geo_gate.py` is named nine times across ARCHITECTURE.md, so a
# whole-file scan would not tell us whether *this* bound enumerates the dir.
DOC_PATH = REPO_ROOT / "ARCHITECTURE.md"
SCRIPTS_DIR = REPO_ROOT / TARGET_ROOT
SECTION_START = "**Batas alat ukur"
SECTION_END = "### 20.12"
SCRIPT_REF = re.compile(r"scripts/([a-z0-9_]+)\.py")


def _doc_section(text, start_marker, end_marker):
    """Text between two markers, or None if either is missing."""
    start = text.find(start_marker)
    if start < 0:
        return None
    end = text.find(end_marker, start + len(start_marker))
    if end < 0:
        return None
    return text[start:end]

_DYNAMIC_IMPORTERS = {"__import__", "import_module"}
_IMPORT_CALL_RE = re.compile(
    r"^\s*(?:from\s+%s\b|import\s+%s\b)" % (TARGET_ROOT, TARGET_ROOT)
)

_DOC_OWNERS = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_TripleQuotes = ('"""', "'''")


def _runtime_sources():
    """Every .py file in the repo that is not tooling, tests, or vendored code.

    Enumerating directories was a hole: `RUNTIME_DIRS` was a hardcoded list, so
    a new top-level package that imports `scripts/` escaped the scan (probe
    MUT-PKG stayed green on 44b3488). Walking the tree with a skip set fixes it
    for the same reason root modules are globbed rather than listed -- new code
    is covered by default instead of by remembering to edit a tuple.
    """
    for path in sorted(REPO_ROOT.rglob("*.py")):
        if not _is_scanned(path.relative_to(REPO_ROOT)):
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


def _docstring_node_ids(tree):
    """Node ids of docstrings: first statement of a module/def/class body."""
    skip = set()
    for node in ast.walk(tree):
        if not isinstance(node, _DOC_OWNERS):
            continue
        body = getattr(node, "body", None)
        if not body:
            continue
        first = body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            skip.add(id(first.value))
    return skip


def _joined_strings(tree):
    """L3 -- concatenate non-docstring string constants so `"scr" + "ipts.x"` shows."""
    skip = _docstring_node_ids(tree)
    parts = [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in skip
    ]
    return "".join(parts)


def _code_only_lines(text):
    """Yield (line_no, line) with triple-quoted string spans and comments removed.

    L4 exists to catch import shapes the AST cannot reach; matching text inside a
    docstring or after a `#` would instead report prose. This is a small state
    machine, not a parser -- it tracks triple quotes and the first `#` outside a
    string, which is everything a line-oriented detector needs.
    """
    in_triple = None
    for line_no, line in enumerate(text.splitlines(), start=1):
        out = []
        i = 0
        length = len(line)
        while i < length:
            if in_triple is not None:
                end = line.find(in_triple, i)
                if end == -1:
                    break
                i = end + len(in_triple)
                in_triple = None
                continue
            matched = None
            for quote in _TripleQuotes:
                if line.startswith(quote, i):
                    matched = quote
                    break
            if matched is not None:
                in_triple = matched
                i += len(matched)
                continue
            char = line[i]
            if char == "#":
                break
            out.append(char)
            i += 1
        yield line_no, "".join(out)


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

    # L4 -- raw text, ignores AST entirely, skips docstrings and comments.
    for line_no, line in _code_only_lines(text):
        if _IMPORT_CALL_RE.match(line):
            hits.append(("L4-raw", "line %d" % line_no))

    return hits


def _clean_env():
    """Environment with every PROBE_* variable removed."""
    return {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PROBE_")
    }


def _run_probe(env):
    return subprocess.run(
        [sys.executable, str(PROBE_APP)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )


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

    def test_every_runtime_dir_is_scanned(self):
        """Guard the guard against an oracle outside this predicate.

        The previous guard re-derived `expected` with the same expression as the
        code under test, so it was a mirror of the bug, not a check on it: it
        stayed green while `ui/pages/` imports went unscanned. `git ls-files` is
        an independent view of what exists. `--others --exclude-standard` is
        required -- without it the oracle is blind to a runtime package that has
        not been committed yet, which is exactly the moment a boundary can slip
        in. If git is unavailable the guard skips loudly instead of falling back
        to `rglob`, because a fallback would restore the mirror.
        """
        try:
            proc = subprocess.run(
                [
                    "git", "ls-files", "-z", "--cached",
                    "--others", "--exclude-standard", "*.py",
                ],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise unittest.SkipTest("git unavailable for the scan oracle: %s" % exc)
        if proc.returncode != 0:
            raise unittest.SkipTest(
                "git ls-files failed rc=%d: %s"
                % (proc.returncode, proc.stderr.decode("utf-8", "replace")[-300:])
            )
        listed = [
            entry for entry in proc.stdout.decode("utf-8", "replace").split("\0")
            if entry
        ]
        self.assertGreater(len(listed), 0, "git ls-files returned nothing")
        expected = {
            REPO_ROOT / entry for entry in listed if _is_scanned(Path(entry))
        }
        missing = sorted(str(p.relative_to(REPO_ROOT)) for p in expected - set(_runtime_sources()))
        self.assertEqual(
            missing,
            [],
            "runtime modules not scanned (hardcoded enumeration crept back in): %s"
            % (missing,),
        )

    def test_is_scanned_predicate_table(self):
        """`_is_scanned` anchors on the first segment -- asserted with no filesystem.

        This is the tooth that kills the "guard mirrors the bug" class: the table
        states the rule directly, so reverting the anchor goes red here even if
        the walk and the guard were re-aligned to match each other.
        """
        table = [
            ("config.py", True),
            ("helpers_probe.py", True),
            ("probe_pkg/__init__.py", True),
            ("probe_pkg/sub/deep.py", True),
            ("ui/pages/x.py", True),
            ("ui/bench/x.py", True),
            ("core/tests/x.py", True),
            # True, not False: Streamlit executes pages/*.py per navigation, so
            # this row is the second guard on MUT-ROOT. Do not "fix" it back to
            # False -- that would re-hide executed code and make the walk the
            # only thing standing between `pages/` and an unscanned runtime import.
            ("pages/x.py", True),
            ("tests/x.py", False),
            ("scripts/x.py", False),
            ("bench/x.py", False),
            (".venv/lib/x.py", False),
            ("__pycache__/x.py", False),
        ]
        for rel, want in table:
            self.assertEqual(
                _is_scanned(Path(rel)),
                want,
                "%s: expected scanned=%s; SKIP_DIRS must match the first segment only"
                % (rel, want),
            )

    def _stderr_of(self, env):
        proc = _run_probe(env)
        self.assertNotEqual(
            proc.returncode,
            0,
            "probe app exited 0; it is not fail-closed for env %r"
            % (sorted(k for k in env if k.startswith("PROBE_")),),
        )
        return proc.stderr.decode("utf-8", "replace")

    def test_probe_app_requires_probe_out(self):
        """PROBE_SAMPLE present, PROBE_OUT absent -> dies naming PROBE_OUT."""
        self.assertTrue(PROBE_APP.is_file(), "probe app missing: %s" % PROBE_APP)
        env = _clean_env()
        env["PROBE_SAMPLE"] = "/dev/null/not-used"
        stderr = self._stderr_of(env)
        self.assertIn(
            "PROBE_OUT",
            stderr,
            "expected PROBE_OUT named in stderr, got: %r" % stderr[-400:],
        )

    def test_probe_app_requires_probe_sample(self):
        """PROBE_OUT present, PROBE_SAMPLE absent -> dies naming PROBE_SAMPLE."""
        self.assertTrue(PROBE_APP.is_file(), "probe app missing: %s" % PROBE_APP)
        env = _clean_env()
        with tempfile.TemporaryDirectory() as tmp:
            env["PROBE_OUT"] = str(Path(tmp) / "probe.json")
            stderr = self._stderr_of(env)
        self.assertIn(
            "PROBE_SAMPLE",
            stderr,
            "expected PROBE_SAMPLE named in stderr, got: %r" % stderr[-400:],
        )

    def test_probe_app_fails_closed_without_env(self):
        """Both PROBE_OUT and PROBE_SAMPLE absent -> non-zero, reason unconstrained."""
        self.assertTrue(PROBE_APP.is_file(), "probe app missing: %s" % PROBE_APP)
        stderr = self._stderr_of(_clean_env())
        self.assertIn(
            "PROBE_",
            stderr,
            "expected a PROBE_ env name in stderr, got: %r" % stderr[-400:],
        )


    def test_scripts_dir_matches_documented_inventory(self):
        """Tooth 3: disk and doc must name the same set of scripts.

        The recurring defect here is not a broken tool -- it is a tool that
        exists on disk while the document does not know it exists (601 lines
        landed in b8ceb47 with no spec line). This is a cross-check against
        ARCHITECTURE.md itself, not an allowlist in Python: the only way to go
        green is to write the spec line, which is what the reader needs anyway.
        """
        self.assertTrue(DOC_PATH.is_file(), "spec doc missing: %s" % DOC_PATH)
        section = _doc_section(
            DOC_PATH.read_text(encoding="utf-8"),
            SECTION_START,
            SECTION_END,
        )
        self.assertIsNotNone(
            section,
            "cannot locate %r .. %r in ARCHITECTURE.md; the bound paragraph "
            "was renamed or moved, so this tooth is blind" % (SECTION_START, SECTION_END),
        )

        documented = {name + ".py" for name in SCRIPT_REF.findall(section)}
        on_disk = {path.name for path in SCRIPTS_DIR.glob("*.py")}

        undocumented = sorted(on_disk - documented)
        self.assertEqual(
            undocumented,
            [],
            "scripts/%s is on disk but not named in ARCHITECTURE.md 20.11.14 "
            "'Batas alat ukur'; add a spec line (what it is, who runs it, and "
            "whether it is an entrypoint) before landing tooling" % (undocumented,),
        )

        stale = sorted(documented - on_disk)
        self.assertEqual(
            stale,
            [],
            "ARCHITECTURE.md 20.11.14 names scripts/%s but the file does not "
            "exist; drop the stale reference or restore the file" % (stale,),
        )


if __name__ == "__main__":
    unittest.main()
