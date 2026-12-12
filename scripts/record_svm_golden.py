"""Rekam golden `decision_function` untuk **9 artefak SVM** + manifest sha256.

Jalankan sekali saat artefak atau versi scikit-learn berubah. Versi tercatat di
header berkas golden. Dipakai oleh `tests/test_svm_golden.py`.

    .venv/bin/python scripts/record_svm_golden.py

Output:
- `tests/golden/svm_decision_function.json` — 3 backbone x 3 split (9 entri)
- `tests/golden/svm_models_manifest.json` — `{relpath: sha256}` untuk seluruh
  berkas `models/` yang dilacak git. Test meng-assert keberadaan **dan** hash,
  jadi artefak hilang/berubah = merah, bukan hijau-kosong.

Kenapa 9, bukan 3: split `70-15-15` dan `80-10-10` memakai artefak berbeda dan
bisa bergeser sendiri saat sklearn berubah perilaku. Mengunci satu split
membiarkan enam sisanya tidak terjaga tanpa satu tes merah.
"""

import hashlib
import json
import pathlib
import subprocess
import sys
import warnings

import numpy as np
import sklearn

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import MODEL_NAMES, get_svm_path  # noqa: E402

SPLIT_SLUGS = ("60-20-20", "70-15-15", "80-10-10")
OUT = ROOT / "tests" / "golden" / "svm_decision_function.json"
MANIFEST = ROOT / "tests" / "golden" / "svm_models_manifest.json"
N_SAMPLES, SEED = 5, 0


def load_pipeline(path):
    import joblib

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # InconsistentVersionWarning saat rekam
        artifact = joblib.load(path)
    return artifact["model"] if isinstance(artifact, dict) else artifact


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tracked_models():
    """Berkas `models/` yang dilacak git: sumber kebenaran inventaris.

    Bukan `rglob`: artefak hasil latihan yang belum di-commit tidak boleh masuk
    manifest, kalau tidak clone bersih merah karena berkas yang tidak pernah
    dikirim.
    """
    out = subprocess.run(
        ["git", "ls-files", "models"], cwd=str(ROOT), capture_output=True, text=True, check=True
    )
    return sorted(line.strip() for line in out.stdout.splitlines() if line.strip())


def main():
    payload = {
        "recorded_with": {
            "python": ".".join(map(str, sys.version_info[:3])),
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
        },
        "input": {"recipe": "np.random.RandomState(0).rand(5, n_features_in_)",
                  "seed": SEED, "n_samples": N_SAMPLES},
        "tolerance": 1e-6,
        "splits": list(SPLIT_SLUGS),
        "artifacts": {},
    }
    for name in MODEL_NAMES:
        for slug in SPLIT_SLUGS:
            pipe = load_pipeline(get_svm_path(name, slug))
            n_features = int(pipe.n_features_in_)
            X = np.random.RandomState(SEED).rand(N_SAMPLES, n_features)
            payload["artifacts"][f"{name}_{slug}"] = {
                "n_features_in": n_features,
                "decision_function": np.round(pipe.decision_function(X), 6).tolist(),
                "predict": pipe.predict(X).tolist(),
                "classes": pipe.classes_.tolist(),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "note": "sha256 isi berkas models/ yang dilacak git; hilang atau berubah = merah",
        "files": {rel: sha256(ROOT / rel) for rel in tracked_models()},
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"wrote {OUT} ({OUT.stat().st_size} bytes), {len(payload['artifacts'])} artifacts, "
          f"sklearn {sklearn.__version__}, numpy {np.__version__}")
    print(f"wrote {MANIFEST} ({len(manifest['files'])} files)")


if __name__ == "__main__":
    main()
