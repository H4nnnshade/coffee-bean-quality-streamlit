"""Rekam golden decision_function dari artefak SVM (jalankan sekali, versi sklearn
dicatat di header). Dipakai oleh tests/test_svm_golden.py.

    .venv/bin/python scripts/record_svm_golden.py        # tulis tests/golden/svm_decision_function.json
"""

import json
import pathlib
import sys
import warnings

import numpy as np
import sklearn

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import MODEL_NAMES, SKENARIO_SLUG, get_svm_path  # noqa: E402

OUT = ROOT / "tests" / "golden" / "svm_decision_function.json"
N_SAMPLES, SEED = 5, 0


def load_pipeline(path):
    import joblib

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # InconsistentVersionWarning saat rekam
        artifact = joblib.load(path)
    return artifact["model"] if isinstance(artifact, dict) else artifact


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
        "artifacts": {},
    }
    for name in MODEL_NAMES:
        for slug in (SKENARIO_SLUG,):
            path = get_svm_path(name, slug)
            pipe = load_pipeline(path)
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
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes), sklearn {sklearn.__version__}")


if __name__ == "__main__":
    main()
