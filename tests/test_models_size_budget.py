"""Anggaran ukuran `models/` diukur dari **objek git**, bukan `du`.

Kenapa bukan `stat`/`du`:
- `du models` menghitung berkas **tak-terlacak**. Run latihan berikutnya menulis
  `models/svm/retrain_v2.joblib` yang belum di-commit -> tes merah padahal yang
  dikirim ke Cloud tidak berubah. Karena itu yang diukur: `git ls-files models`,
  dan berkas untracked dilaporkan sebagai temuan terpisah.
- Riwayat tidak dijaga oleh `du`. Setelah retrain pertama mengganti satu
  `.joblib` 55 MB, blob lama **tetap di `.git` selamanya** sementara `models/`
  turun -- clone membengkak tanpa satu tes merah. Angka yang benar diambil dari
  `git rev-list --objects --all` + `git cat-file --batch-check`.

Keputusan @dara: `models/` **tetap di git** (tanpa LFS, tanpa release artifact).
Semua berkas < 100 MB (batas keras per-file GitHub), total < 1 GB. Tes ini
mendeteksi pertumbuhan **sebelum** jadi masalah, bukan sesudah.
"""

import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELS = "models"
MAX_FILE_BYTES = 90 * 1024 * 1024      # 90 MB: beri ruang di bawah batas 100 MB GitHub
MAX_TOTAL_BYTES = 500 * 1024 * 1024    # 500 MB total objek models/ di seluruh riwayat


def git(*args, check=True):
    out = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True)
    if check and out.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} gagal: {out.stderr.strip()}")
    return out.stdout


def tracked_files():
    return sorted(line.strip() for line in git("ls-files", MODELS).splitlines() if line.strip())


def history_objects():
    """[(path, size)] untuk setiap objek blob di bawah `models/`, seluruh riwayat.

    `--objects` mencantumkan tree juga; yang dihitung hanya blob, dan tree
    diabaikan karena kecil (dan bukan isi artefak).
    """
    listing = git("rev-list", "--objects", "--all")
    wanted = []
    for line in listing.splitlines():
        parts = line.split(" ", 1)
        if len(parts) != 2 or not parts[1].startswith(f"{MODELS}/"):
            continue
        wanted.append(parts)
    if not wanted:
        return []

    batch = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objecttype) %(objectsize)"],
        cwd=str(ROOT), input="\n".join(sha for sha, _ in wanted) + "\n",
        capture_output=True, text=True, check=True,
    )
    rows = []
    for (sha, path), meta in zip(wanted, batch.stdout.splitlines()):
        kind, _, size = meta.partition(" ")
        if kind == "blob":
            rows.append((path, int(size)))
    return rows


class TestModelsSizeBudget(unittest.TestCase):
    def test_no_untracked_artifact_left_behind(self):
        untracked = git("ls-files", "-o", "--exclude-standard", MODELS).split()
        self.assertEqual(untracked, [],
                         "ada berkas models/ tak-terlacak: artefak lupa di-commit, atau "
                         "sampah run latihan. Anggaran diukur dari berkas ter-track -- "
                         "yang tak-terlacak tidak dikirim ke Cloud.")

    def test_every_tracked_file_under_github_hard_limit(self):
        for rel in tracked_files():
            size = (ROOT / rel).stat().st_size
            self.assertLess(size, MAX_FILE_BYTES,
                            f"{rel} = {size / 1024 / 1024:.1f} MB, di atas anggaran "
                            f"{MAX_FILE_BYTES // 1024 // 1024} MB (batas keras GitHub 100 MB)")

    def test_history_total_within_budget(self):
        objects = history_objects()
        self.assertTrue(objects, "tidak ada objek models/ terbaca dari git -- ukuran tak terukur")
        total = sum(size for _, size in objects)
        self.assertLess(total, MAX_TOTAL_BYTES,
                        f"objek models/ di seluruh riwayat: {total / 1024 / 1024:.1f} MB "
                        f"({len(objects)} blob) melewati anggaran "
                        f"{MAX_TOTAL_BYTES // 1024 // 1024} MB")

    def test_history_covers_current_working_tree(self):
        """Blob hantu di riwayat hanya terlihat kalau yang dihitung riwayat, bukan
        `du`. Sanity: setiap berkas ter-track punya objek di riwayat dengan ukuran
        kerja yang sama."""
        sizes = dict(history_objects())
        for rel in tracked_files():
            self.assertIn(rel, sizes, f"{rel} ter-track tapi tidak ada di riwayat git")
            self.assertEqual(sizes[rel], (ROOT / rel).stat().st_size,
                             f"{rel}: ukuran objek git != ukuran berkas kerja "
                             "(LFS pointer? checkout rusak?)")


if __name__ == "__main__":
    unittest.main()
