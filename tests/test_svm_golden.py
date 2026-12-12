"""Golden test angka SVM: mengunci output artefak terhadap drift scikit-learn.

Kenapa ada: `models/svm/*.joblib` dipickle pada scikit-learn **1.6.1** (lihat
`recorded_with` di berkas golden). Selama pin-nya range, Cloud dan lokal bisa
memasang versi berbeda dan sklearn hanya mengeluarkan `InconsistentVersionWarning`
("invalid results. Use at your own risk") -- angka klasifikasi bisa bergeser tanpa
satu pun tes merah.

Dua lapis, keduanya wajib **merah** saat artefak hilang:

1. `svm_models_manifest.json` -- `{relpath: sha256}` untuk 19 berkas `models/`
   yang dilacak git. Hilang atau berubah 1 byte = gagal di sini, **sebelum** angka
   dibandingkan. Versi lama memakai `skipTest`, sehingga `MODEL_DIR` kosong
   menghasilkan `1 passed, 1 skipped` -- guard mati tepat saat `models/` dipindah.
2. `svm_decision_function.json` -- 3 backbone x 3 split = **9 entri**; split
   `70-15-15`/`80-10-10` punya artefak sendiri dan bisa bergeser sendiri.

Rekam ulang HANYA setelah model dilatih ulang dan pergeseran angka dijelaskan:

    .venv/bin/python scripts/record_svm_golden.py

Toleransi 1e-6: perubahan >= 1e-6 pada skor SVM = perilaku berubah.
"""

import hashlib
import json
import pathlib
import sys
import unittest
import warnings

ROOT = pathlib.Path(__file__).resolve().parents[1]
GOLDEN_PATH = ROOT / "tests" / "golden" / "svm_decision_function.json"
MANIFEST_PATH = ROOT / "tests" / "golden" / "svm_models_manifest.json"

try:
    import numpy as np
    import sklearn
    sys.path.insert(0, str(ROOT))
    from config import MODEL_NAMES, get_svm_path

    _IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - lingkungan tanpa deps
    _IMPORT_ERROR = exc


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@unittest.skipIf(_IMPORT_ERROR is not None, f"dependency tidak tersedia: {_IMPORT_ERROR}")
class TestModelArtifactsPresent(unittest.TestCase):
    """Inventaris dihitung dari manifest, bukan dari nama yang di-hardcode."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["files"]
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))

    def test_every_manifest_entry_exists_with_matching_hash(self):
        self.assertTrue(self.manifest, "manifest kosong = tidak ada yang dikunci")
        missing = [rel for rel in self.manifest if not (ROOT / rel).is_file()]
        self.assertEqual(
            missing, [],
            "artefak hilang (MODEL_DIR salah? models/ dipindah?): tes ini WAJIB merah "
            "-- jangan dikembalikan ke skipTest",
        )
        corrupt = [rel for rel, expected in self.manifest.items()
                   if sha256(ROOT / rel) != expected]
        self.assertEqual(corrupt, [],
                         "isi artefak berubah dari yang direkam; kalau memang retrain, "
                         "rekam ulang golden + manifest")

    def test_manifest_covers_every_tracked_svm_artifact(self):
        on_disk = sorted(p.name for p in (ROOT / "models" / "svm").glob("*.joblib"))
        in_manifest = sorted(pathlib.Path(rel).name for rel in self.manifest
                             if rel.startswith("models/svm/"))
        self.assertEqual(in_manifest, on_disk,
                         "manifest dan isi models/svm tidak sinkron (berkas lupa direkam?)")
        self.assertEqual(len(on_disk), len(MODEL_NAMES) * 3,
                         f"harus 9 artefak (3 backbone x 3 split), ada {len(on_disk)}")

    def test_golden_covers_every_artifact(self):
        expected = {f"{name}_{slug}" for name in MODEL_NAMES
                    for slug in ("60-20-20", "70-15-15", "80-10-10")}
        self.assertEqual(set(self.golden["artifacts"]), expected,
                         "golden harus 9 entri; split yang tidak dikunci = drift tak terdeteksi")


@unittest.skipIf(_IMPORT_ERROR is not None, f"dependency tidak tersedia: {_IMPORT_ERROR}")
class TestSvmDecisionFunctionGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        cls.tol = cls.golden["tolerance"]

    def test_golden_recorded_with_pinned_sklearn(self):
        """Berkas golden dan requirements.txt harus menyebut versi yang sama.

        Kalau merah: samakan pin-nya dulu, jangan rekam ulang golden untuk
        membungkamnya.
        """
        recorded = self.golden["recorded_with"]["scikit_learn"]
        self.assertEqual(
            sklearn.__version__, recorded,
            f"sklearn terpasang {sklearn.__version__} != versi artefak {recorded}",
        )

    def test_numpy_major_matches_recorded(self):
        """numpy tidak dipin eksak (transitif lewat pandas), jadi major-nya
        dikunci di sini: sklearn 1.6.1 di-wheel-kan terhadap ABI numpy 2, dan
        pergeseran major bisa menggeser `decision_function` tanpa tes merah."""
        recorded = self.golden["recorded_with"]["numpy"]
        self.assertEqual(
            np.__version__.split(".")[0], recorded.split(".")[0],
            f"numpy {np.__version__} beda major dari rekaman {recorded}",
        )

    def test_decision_function_matches_recorded(self):
        for key, expected in sorted(self.golden["artifacts"].items()):
            name, slug = key.rsplit("_", 1)
            path = get_svm_path(name, slug)
            if not path.exists():
                self.fail(f"artefak tidak ada: {path} (MODEL_DIR?) -- "
                          "golden tidak boleh hijau tanpa artefak")
            import joblib

            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                artifact = joblib.load(path)
            pipe = artifact["model"] if isinstance(artifact, dict) else artifact

            n_features = expected["n_features_in"]
            self.assertEqual(int(pipe.n_features_in_), n_features)
            X = np.random.RandomState(self.golden["input"]["seed"]).rand(
                self.golden["input"]["n_samples"], n_features
            )

            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                scores = pipe.decision_function(X)
                labels = pipe.predict(X)

            np.testing.assert_allclose(
                scores, np.asarray(expected["decision_function"]),
                rtol=0, atol=self.tol,
                err_msg=f"{key}: decision_function bergeser > {self.tol}",
            )
            self.assertEqual(list(map(int, labels)), expected["predict"],
                             f"{key}: kelas hasil predict berubah")
            self.assertEqual(list(map(int, pipe.classes_)), expected["classes"])


if __name__ == "__main__":
    unittest.main()
