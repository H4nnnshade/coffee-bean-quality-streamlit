"""Anggaran ukuran `models/` diukur dari **objek git**, bukan `du`.

Kenapa bukan `stat`/`du`:
- `du models` menghitung berkas **tak-terlacak**. Run latihan berikutnya menulis
  `models/svm/retrain_v2.joblib` yang belum di-commit -> tes merah padahal yang
  dikirim ke Cloud tidak berubah. Karena itu yang diukur: `git ls-files models`,
  dan berkas untracked dilaporkan sebagai temuan terpisah.
- Riwayat tidak dijaga oleh `du`. Setelah retrain pertama mengganti satu
  `.joblib` 55 MB, blob lama **tetap di `.git` selamanya** sementara `models/`
  turun -- clone membengkak tanpa satu tes merah. Angka yang benar diambil dari
  `git rev-list --objects HEAD` + `git cat-file --batch-check`.

Kenapa `HEAD` dan `git ls-tree -r -l HEAD`, bukan `--all` dan `dict(history)`:
- `rev-list --objects --all` memindai seluruh `refs/heads/*`, `refs/remotes/*`,
  dan `refs/stash`; branch eksperimen retrain yang belum di-merge bisa membuat
  `main` merah (> 500 MB) padahal riwayat `main` tidak bertambah sebyte pun.
- `rev-list --objects` mencetak objek **terbaru dulu, tertua terakhir** dan cuma
  mencetak setiap SHA sekali. `dict(history_objects())` menimpa tiap path
  dengan ukuran **blob paling tua** (gagal palsu pada retrain pertama) dan
  menghilangkan path kedua bila dua berkas identik. `git ls-tree -r -l HEAD`
  memetakan setiap path di `HEAD` ke ukuran blob `HEAD`-nya masing-masing.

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
MAX_TOTAL_BYTES = 500 * 1024 * 1024    # 500 MB total objek models/ di riwayat HEAD


def git(*args, check=True, repo_root=ROOT):
    out = subprocess.run(["git", *args], cwd=str(repo_root), capture_output=True, text=True)
    if check and out.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} gagal: {out.stderr.strip()}")
    return out.stdout


def tracked_files(repo_root=ROOT):
    return sorted(
        line.strip() for line in git("ls-files", MODELS, repo_root=repo_root).splitlines() if line.strip()
    )


def history_objects(repo_root=ROOT):
    """[(path, size)] untuk setiap objek blob unik di bawah `models/` sepanjang riwayat HEAD.

    `--objects` mencantumkan tree juga; yang dihitung hanya blob, dan tree
    diabaikan karena kecil (dan bukan isi artefak). Setiap SHA dicetak sekali
    oleh `rev-list`, jadi penjumlahan tidak menghitung ulang blob yang identik.
    """
    listing = git("rev-list", "--objects", "HEAD", repo_root=repo_root)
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
        cwd=str(repo_root), input="\n".join(sha for sha, _ in wanted) + "\n",
        capture_output=True, text=True, check=True,
    )
    rows = []
    for (_, path), meta in zip(wanted, batch.stdout.splitlines()):
        kind, _, size = meta.partition(" ")
        if kind == "blob":
            rows.append((path, int(size)))
    return rows


def head_tree_sizes(repo_root=ROOT):
    """{relpath: size} untuk seluruh blob `models/` di `HEAD` via `git ls-tree -r -l HEAD`."""
    listing = git("ls-tree", "-r", "-l", "HEAD", "--", MODELS, repo_root=repo_root)
    sizes = {}
    for line in listing.splitlines():
        if not line.strip():
            continue
        meta, sep, path = line.partition("\t")
        if not sep:
            raise AssertionError(f"baris ls-tree tak terduga: {line!r}")
        parts = meta.split()
        if len(parts) < 4:
            raise AssertionError(f"metadata ls-tree tak lengkap: {line!r}")
        _, kind, _, size_str = parts[:4]
        if kind == "blob":
            sizes[path] = int(size_str)
    return sizes


class TestModelsSizeBudget(unittest.TestCase):
    def test_no_untracked_artifact_left_behind(self):
        untracked = git("ls-files", "-o", "--exclude-standard", MODELS).split()
        self.assertEqual(untracked, [],
                         "ada berkas models/ tak-terlacak: artefak lupa di-commit, atau "
                         "sampah run latihan. Anggaran diukur dari berkas ter-track -- "
                         "yang tak-terlacak tidak dikirim ke Cloud.")

    def test_every_tracked_file_and_history_blob_under_github_hard_limit(self):
        for rel, size in history_objects():
            self.assertLess(size, MAX_FILE_BYTES,
                            f"blob riwayat {rel} = {size / 1024 / 1024:.1f} MB, di atas anggaran "
                            f"{MAX_FILE_BYTES // 1024 // 1024} MB (batas keras GitHub 100 MB)")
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
                        f"objek models/ di riwayat HEAD: {total / 1024 / 1024:.1f} MB "
                        f"({len(objects)} blob) melewati anggaran "
                        f"{MAX_TOTAL_BYTES // 1024 // 1024} MB")

    def test_history_covers_current_working_tree(self):
        """Bandingkan ukuran berkas kerja terhadap blob `HEAD` (`git ls-tree -r -l HEAD`),
        bukan `dict(history_objects())` yang tertimpa blob paling tua pada berkas
        multi-commit dan kehilangan path kedua saat dua berkas identik."""
        sizes = head_tree_sizes()
        for rel in tracked_files():
            self.assertIn(rel, sizes, f"{rel} ter-track tapi tidak ada di HEAD")
            self.assertEqual(sizes[rel], (ROOT / rel).stat().st_size,
                             f"{rel}: ukuran blob HEAD != ukuran berkas kerja "
                             "(LFS pointer? checkout rusak? edit belum di-commit?)")


if __name__ == "__main__":
    unittest.main()
