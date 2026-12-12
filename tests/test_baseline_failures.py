"""Konsumsi `tests/known_failures_py312.txt` supaya baseline tidak jadi dokumen mati.

Baseline 19 node ID direkam di **CPython 3.12** (`pip freeze` di header berkas),
interpreter yang benar-benar dikirim ke Streamlit Cloud setelah #24 merge.
Versi lama merekam 3.9.6; env itu tidak bisa dibangun ulang dari
`requirements.txt` yang di-commit (`torch==2.15.0` menuntut `>=3.11`), jadi guard
itu menjaga environment yang tidak ada. Sekarang tes ini jalan di 3.12 dan
men-skip diri di interpreter lain.

Kenapa harus ada tes, bukan sekadar berkas: daftar kegagalan yang tidak dibaca
siapa pun akan basi dalam satu sprint. Aturannya **shrink-only**:
- node di kandidat tapi tidak di baseline -> regresi (merah),
- node di baseline tapi tidak lagi gagal -> berkas harus diperbarui (merah) dengan
  pesan "hapus dari baseline", supaya daftar bergerak ke nol, bukan mengeras jadi
  izin kosong untuk 19 kegagalan selamanya,
- jumlah baseline tidak boleh naik: tidak ada cara menambah baris tanpa menambah
  kegagalan nyata, dan itu sudah merah di arah pertama.

Verdict tidak boleh bergantung lingkungan developer: `PYTEST_ADDOPTS` di `.zshrc`
orang lain bisa menyaring suite anak (`-k segmented` -> `0 failed, 29 passed, 202
deselected`) dan membuat guard ini memerah dengan pesan "baseline basi" padahal
tidak ada yang basi. Semua variabel yang mengubah koleksi/test selection di-pop.
"""

import os
import pathlib
import subprocess
import sys
import unittest

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASELINE = ROOT / "tests" / "known_failures_py312.txt"
COMPARE = ROOT / "scripts" / "compare_failures.py"
CHILD_ENV = "COFFEE_BASELINE_CHILD"

# Variabel yang mengubah koleksi/selection/import anak. Yang diwarisi membuat
# verdict guard bergantung shell developer, bukan kode.
STRIPPED_ENV = ("PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS",
                "PYTHONWARNINGS", "PYTEST_XDIST_WORKER")


def header_meta(text):
    """`# key: value` di kepala berkas -> dict. Sumber angka, bukan `assertIn`."""
    meta = {}
    for line in text.splitlines():
        if not line.startswith("#"):
            break
        body = line.lstrip("#").strip()
        if ":" in body:
            key, _, value = body.partition(":")
            meta[key.strip()] = value.strip()
    return meta


@unittest.skipUnless(sys.version_info[:2] == (3, 12),
                     "baseline py312: interpreter yang dikirim ke Cloud")
class TestKnownFailuresPy312(unittest.TestCase):
    def test_baseline_header_matches_running_interpreter(self):
        """Header dibandingkan dengan **objek versi** yang benar-benar jalan,
        bukan dicocokkan sebagai teks: sumbu inilah yang bikin 19 vs 21 di #22."""
        self.assertTrue(BASELINE.is_file(), f"baseline hilang: {BASELINE.name}")
        meta = header_meta(BASELINE.read_text(encoding="utf-8"))

        self.assertEqual(meta.get("pytest"), pytest.__version__,
                         "versi pytest terpasang != header baseline")
        expected_minor = ".".join(meta.get("python", "").split(".")[:2])
        running_minor = f"{sys.version_info.major}.{sys.version_info.minor}"
        self.assertEqual(expected_minor, running_minor,
                         "minor python terpasang != header baseline")

    def test_baseline_file_is_live(self):
        if os.environ.get(CHILD_ENV):  # jangan rekursi: anak tidak menjalankan tes ini lagi
            self.skipTest("nested run")

        text = BASELINE.read_text(encoding="utf-8")
        baseline_nodes = [line for line in text.splitlines()
                          if line.strip() and not line.startswith("#")]
        self.assertTrue(baseline_nodes, "baseline kosong = tidak ada yang dikunci")
        self.assertEqual(int(header_meta(text)["count"]), len(baseline_nodes),
                         "header `count` != jumlah baris node")

        env = dict(os.environ, **{CHILD_ENV: "1"})
        for key in STRIPPED_ENV:
            env.pop(key, None)
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-rf", "--tb=no", "-p", "no:cacheprovider"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900,
        )
        transcript = ROOT / "tests" / ".py312_run.tmp"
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
            "node gagal baru muncul di 3.12 (regresi), atau satu kegagalan lama sudah "
            "diperbaiki dan berkas baseline belum diperbarui:\n" + diff.stdout + diff.stderr,
        )
        self.assertIn(
            "only in baseline (0):", diff.stdout,
            "baseline memuat node yang sudah tidak gagal -- HAPUS barisnya dari "
            f"{BASELINE.name} (aturan shrink-only), jangan biarkan basi:\n" + diff.stdout,
        )
        self.assertIn("only in candidate (0):", diff.stdout, diff.stdout)


if __name__ == "__main__":
    unittest.main()
