"""Golden test angka SVM: mengunci output artefak terhadap drift scikit-learn.

Kenapa ada: `models/svm/*.joblib` dipickle pada scikit-learn **1.6.1** (lihat
`recorded_with` di berkas golden). Selama pin-nya range (`>=1.3.0`), Cloud dan
lokal bisa memasang versi berbeda dan sklearn hanya mengeluarkan
`InconsistentVersionWarning` ("invalid results. Use at your own risk") -- angka
klasifikasi bisa bergeser tanpa satu pun tes merah. Tes ini membandingkan
`decision_function` dan `predict` dengan nilai yang direkam dari artefak asli.

Rekam ulang HANYA setelah model dilatih ulang dan pergeseran angka dijelaskan:

    .venv/bin/python scripts/record_svm_golden.py

Toleransi 1e-6: perubahan >= 1e-6 pada skor SVM = perilaku berubah.
"""

import json
import pathlib
import sys
import unittest
import warnings

ROOT = pathlib.Path(__file__).resolve().parents[1]
GOLDEN_PATH = ROOT / "tests" / "golden" / "svm_decision_function.json"

try:
    import numpy as np
    import sklearn
    sys.path.insert(0, str(ROOT))
    from config import get_svm_path

    _IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - lingkungan tanpa deps
    _IMPORT_ERROR = exc


@unittest.skipIf(_IMPORT_ERROR is not None, f"dependency tidak tersedia: {_IMPORT_ERROR}")
class TestSvmDecisionFunctionGolden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        cls.tol = cls.golden["tolerance"]

    def test_golden_recorded_with_pinned_sklearn(self):
        """Berkas golden dan requirements.txt harus menyebut versi yang sama.

        Kalau tes ini merah: pin `scikit-learn==...` di requirements.txt dan
        `recorded_with.scikit_learn` tidak lagi sinkron -- jangan rekam ulang
        golden untuk membungkamnya, samakan pin-nya dulu.
        """
        recorded = self.golden["recorded_with"]["scikit_learn"]
        self.assertEqual(
            sklearn.__version__, recorded,
            f"sklearn terpasang {sklearn.__version__} != versi artefak {recorded}",
        )

    def test_decision_function_matches_recorded(self):
        for key, expected in self.golden["artifacts"].items():
            name, slug = key.rsplit("_", 1)[0], "60-20-20"
            path = get_svm_path(name, slug)
            if not path.exists():
                self.skipTest(f"artefak tidak ada: {path} (MODEL_DIR?)")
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
