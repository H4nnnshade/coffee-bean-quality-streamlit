"""Kontrak dependency: setiap baris torch/torchvision dipin per platform.

Kenapa tuple, bukan dict: `torch` muncul **dua kali** (linux `+cpu`, macOS polos).
Parser `dict` last-wins akan membuang salah satunya dan guard-nya tetap hijau --
persis kelas hijau-palsu yang jadi alasan berkas ini berbentuk tuple set.

Yang dikunci:
- `--extra-index-url https://download.pytorch.org/whl/cpu` (sumber `+cpu`)
- 4 pasang pin lengkap dengan markernya (linux `+cpu`, darwin arm64 tanpa `+cpu`)
- tanpa `--hash` (mode hash pip global: semua baris wajib `==` + hash per platform)
- `scikit-learn==1.6.1` selaras dengan `tests/golden/svm_decision_function.json`
- tidak ada `runtime.txt`/`.python-version`: Cloud tidak membacanya, interpreter
  dipilih di dialog Advanced settings saat deploy
"""

import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
GOLDEN = ROOT / "tests" / "golden" / "svm_decision_function.json"
PYTORCH_INDEX = "https://download.pytorch.org/whl/cpu"

EXPECTED_PINS = {
    ("torch", "==2.15.0+cpu", 'sys_platform == "linux"'),
    ("torchvision", "==0.29.2+cpu", 'sys_platform == "linux"'),
    ("torch", "==2.15.0", 'sys_platform == "darwin" and platform_machine == "arm64"'),
    ("torchvision", "==0.29.2", 'sys_platform == "darwin" and platform_machine == "arm64"'),
}


def requirement_lines(path=REQUIREMENTS):
    """Baris efektif: komentar dipotong, kosong dibuang, urutan dipertahankan."""
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def parsed_requirements(path=REQUIREMENTS):
    """(pins[list of tuple], index_urls, options) -- tuple, bukan dict."""
    pins, indexes, options = [], [], []
    for line in requirement_lines(path):
        if line.startswith("-i ") or line.startswith("--index-url"):
            indexes.append(line.split("=", 1)[-1].strip().strip('"'))
            continue
        if line.startswith("-e") or line.startswith("--"):
            options.append(line)
            continue
        name, sep, version = line.partition("==")
        if not sep:  # range pin atau URL requirement
            name, sep, version = line.partition(">=")
        spec = f"=={version.strip()}" if sep == "==" else line
        if ";" in spec:
            spec, _, marker = spec.partition(";")
            marker = " ".join(marker.split()).strip()
        else:
            marker = ""
        pins.append((name.strip(), spec.strip(), marker))
    return pins, indexes, options


class TestDependencyPins(unittest.TestCase):
    def test_pytorch_cpu_index_declared(self):
        _, _, options = parsed_requirements()
        extra = [o for o in options if o.startswith("--extra-index-url")]
        self.assertEqual(
            [o.split(None, 1)[-1].strip().strip('"') for o in extra], [PYTORCH_INDEX],
            "index +cpu hilang: pin ==2.15.0+cpu tidak akan pernah resolve",
        )

    def test_four_platform_pins_exact(self):
        pins, _, _ = parsed_requirements()
        torch_pins = {p for p in pins if p[0] in ("torch", "torchvision")}
        self.assertEqual(
            torch_pins, EXPECTED_PINS,
            "pin torch/torchvision berubah: periksa ulang wheel per platform",
        )

    def test_each_pair_is_exact_pin(self):
        pins, _, _ = parsed_requirements()
        for name, spec, marker in pins:
            if name in ("torch", "torchvision"):
                self.assertTrue(spec.startswith("=="), f"{name} bukan pin eksak: {spec}")
                self.assertTrue(marker, f"{name} tanpa marker platform -> dua baris saling menimpa")

    def test_no_hash_mode(self):
        # Komentar boleh menyebut --hash (dokumentasi alasan); yang dilarang adalah
        # opsi pip yang benar-benar aktif.
        active = requirement_lines()
        offenders = [line for line in active if "--hash" in line or " @ " in line]
        self.assertEqual(
            offenders, [],
            "mode hash pip global: semua requirement wajib ==+hash per platform; "
            "URL requirement juga tidak dipin",
        )

    def test_sklearn_pinned_to_artifact_version(self):
        pins, _, _ = parsed_requirements()
        sklearn_specs = [spec for name, spec, _ in pins if name == "scikit-learn"]
        self.assertEqual(len(sklearn_specs), 1, "scikit-learn harus muncul sekali")
        recorded = json.loads(GOLDEN.read_text(encoding="utf-8"))["recorded_with"]["scikit_learn"]
        self.assertEqual(
            sklearn_specs[0], f"=={recorded}",
            f"pin scikit-learn != versi artefak {recorded} (drift = angka bergeser tanpa tes merah)",
        )


class TestNoFakeInterpreterPin(unittest.TestCase):
    def test_no_runtime_txt_or_python_version(self):
        for name in ("runtime.txt", ".python-version"):
            self.assertFalse(
                (ROOT / name).exists(),
                f"{name} tidak dibaca Community Cloud; pin lewat Advanced settings + README",
            )

    def test_readme_states_manual_step(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Advanced settings", readme)
        self.assertIn("Apple Silicon", readme, "wheel torch 2.15.0 tidak ada untuk Intel")


if __name__ == "__main__":
    unittest.main()
