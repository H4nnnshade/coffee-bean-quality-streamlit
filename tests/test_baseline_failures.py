"""Konsumsi `tests/known_failures_py39.txt` supaya baseline tidak jadi dokumen mati.

Baseline 19 node ID direkam di CPython 3.9.6 (`pip freeze` di header berkas) --
**sebelum** `torch==2.15.0` (Requires-Python `>=3.11`) masuk `main`. Setelah #24
merge, baseline ini tidak bisa direproduksi lagi: `.venv` 3.9 tidak bisa dipasangi
torch tersebut. Karena itu tes ini **hanya jalan di CPython 3.9** dan men-skip
diri sendiri di interpreter lain.

Kenapa harus ada tes, bukan sekadar berkas: daftar kegagalan yang tidak dibaca
siapa pun akan basi dalam satu sprint. Dua arah:
- node di kandidat tapi tidak di baseline -> regresi (merah),
- node di baseline tapi tidak lagi gagal -> berkas harus diperbarui (merah),
  kalau tidak baseline berubah jadi izin kosong untuk 19 kegagalan selamanya.
"""

import os
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASELINE = ROOT / "tests" / "known_failures_py39.txt"
COMPARE = ROOT / "scripts" / "compare_failures.py"
CHILD_ENV = "COFFEE_BASELINE_CHILD"


@unittest.skipUnless(sys.version_info[:2] == (3, 9),
                     "baseline py39: torch 2.15.0 menuntut >=3.11, 3.9 tidak bisa direproduksi")
class TestKnownFailuresPy39(unittest.TestCase):
    def test_baseline_file_is_live(self):
        """Suite 3.9 nyata == baseline terekam, dua arah."""
        if os.environ.get(CHILD_ENV):  # jangan rekursi: anak tidak menjalankan tes ini lagi
            self.skipTest("nested run")

        self.assertTrue(BASELINE.is_file(), "baseline py39 hilang")
        text = BASELINE.read_text(encoding="utf-8")
        self.assertIn("# pytest: 8.4.2", text, "versi reporter wajib tercatat, bukan diasumsikan")
        self.assertIn("# python: 3.9.6", text)

        baseline_nodes = [line for line in text.splitlines()
                          if line.strip() and not line.startswith("#")]
        self.assertTrue(baseline_nodes, "baseline kosong = tidak ada yang dikunci")

        env = dict(os.environ, **{CHILD_ENV: "1"})
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-rf", "--tb=no", "-p", "no:cacheprovider"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900,
        )
        transcript = ROOT / "tests" / ".py39_run.tmp"
        transcript.write_text(run.stdout, encoding="utf-8")
        try:
            diff = subprocess.run(
                [sys.executable, str(COMPARE), "--baseline", str(BASELINE),
                 "--candidate", str(transcript)],
                cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
            )
        finally:
            transcript.unlink(missing_ok=True)

        self.assertEqual(
            diff.returncode, 0,
            "node gagal baru muncul di 3.9 (regresi) atau baseline basi:\n"
            + diff.stdout + diff.stderr,
        )
        self.assertIn(
            "only in baseline (0):", diff.stdout,
            "baseline memuat node yang sudah tidak gagal -- perbarui berkas, jangan biarkan basi:\n"
            + diff.stdout,
        )


if __name__ == "__main__":
    unittest.main()
