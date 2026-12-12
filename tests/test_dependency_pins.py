"""Kontrak dependency: setiap baris torch/torchvision dipin per platform.

Kenapa tuple, bukan dict: `torch` muncul **dua kali** (linux `+cpu`, non-linux
polos). Parser `dict` last-wins akan membuang salah satunya dan guard-nya tetap
hijau -- persis kelas hijau-palsu yang jadi alasan berkas ini berbentuk tuple set.

Kenapa marker non-linux berbentuk `sys_platform != "linux"`, bukan
`sys_platform == "darwin" and platform_machine == "arm64"`: marker yang terlalu
sempit membuat Intel Mac dan Windows **tidak match baris apa pun**. pip lalu
selesai `rc=0` tanpa `torch` terpasang, dan app baru meledak `ImportError` jauh di
`services/predictor.py`. Kegagalan senyap. Dengan `!= "linux"` baris tetap match
di Intel Mac, resolver gagal keras (`No matching distribution found`) karena wheel
macOS torch 2.15.0 hanya `macosx_14_0_arm64` -- pesan benar, bukan ledakan nanti.

Yang dikunci:
- `--extra-index-url https://download.pytorch.org/whl/cpu` (sumber `+cpu`)
- 4 pasang pin lengkap dengan markernya (linux `+cpu`, non-linux polos)
- tiap platform: **tepat satu** baris `torch` dan **tepat satu** `torchvision`
- marker tidak boleh menyebut `platform_machine` (kelas 0-match di atas)
- tanpa `--hash` (mode hash pip global: semua baris wajib `==` + hash per platform)
- `scikit-learn==1.6.1` selaras dengan `tests/golden/svm_decision_function.json`
- dukungan interpreter cocok dengan inventaris wheel terekam (README punya data)
- tidak ada `runtime.txt`/`.python-version`: Cloud tidak membacanya
"""

import json
import pathlib
import unittest

from packaging.markers import Marker, default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

ROOT = pathlib.Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements.txt"
README = ROOT / "README.md"
GOLDEN_SVM = ROOT / "tests" / "golden" / "svm_decision_function.json"
GOLDEN_DEPS = ROOT / "tests" / "golden" / "dependency_metadata.json"
PYTORCH_INDEX = "https://download.pytorch.org/whl/cpu"

EXPECTED_PINS = {
    ("torch", "==2.15.0+cpu", 'sys_platform == "linux"'),
    ("torchvision", "==0.29.2+cpu", 'sys_platform == "linux"'),
    ("torch", "==2.15.0", 'sys_platform != "linux"'),
    ("torchvision", "==0.29.2", 'sys_platform != "linux"'),
}

def closed_environment(sys_platform, platform_machine, os_name, platform_system,
                       python="3.12.16", platform_release="6.1.0",
                       platform_version="#1 SMP PREEMPT_DYNAMIC"):
    """Environment marker **tertutup**: kesebelas kunci `default_environment()`.

    Kenapa wajib lengkap: `Marker(...).evaluate({"sys_platform": "win32"})` tetap
    mengisi variabel yang tidak diberikan dari **interpreter host**. Diukur:
    `Marker('platform_machine == "arm64"').evaluate({"sys_platform": "win32"})`
    -> `True` di Mac arm64. Akibatnya matriks bisa hijau di macOS dan merah di
    runner Linux untuk commit yang sama -- guard yang verdict-nya bergantung OS
    penjalan bukan guard.
    """
    return {
        "implementation_name": "cpython",
        "implementation_version": python,
        "os_name": os_name,
        "platform_machine": platform_machine,
        "platform_python_implementation": "CPython",
        "platform_release": platform_release,
        "platform_system": platform_system,
        "platform_version": platform_version,
        "python_full_version": python,
        "python_version": ".".join(python.split(".")[:2]),
        "sys_platform": sys_platform,
    }


# Matriks platform yang harus punya tepat satu pin jatuh tempo.
PLATFORMS = {
    "linux/x86_64": closed_environment("linux", "x86_64", "posix", "Linux"),
    "linux/aarch64": closed_environment("linux", "aarch64", "posix", "Linux"),
    "darwin/arm64": closed_environment("darwin", "arm64", "posix", "Darwin",
                                       platform_release="24.6.0"),
    "darwin/x86_64": closed_environment("darwin", "x86_64", "posix", "Darwin",
                                        platform_release="24.6.0"),
    "win32/AMD64": closed_environment("win32", "AMD64", "nt", "Windows",
                                      platform_release="10", platform_version="10.0.26100"),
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


def matches(marker_text, environment):
    if not marker_text:
        return True
    return Marker(marker_text).evaluate(environment)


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

    def test_every_supported_platform_resolves_exactly_one_pin(self):
        """Nol match = pip hijau tanpa torch (bug senyap). Dua match = satu baris
        menimpa yang lain. Keduanya merah di sini, di kelima platform."""
        pins, _, _ = parsed_requirements()
        for label, environment in PLATFORMS.items():
            for package in ("torch", "torchvision"):
                hits = [pin for pin in pins
                        if pin[0] == package and matches(pin[2], environment)]
                self.assertEqual(
                    len(hits), 1,
                    f"{label}: {package} cocok {len(hits)} baris "
                    f"({'pip sukses tanpa paket' if not hits else 'pin bertumpuk'})",
                )

    def test_matrix_environments_are_closed(self):
        """Environment matriks harus penuh: kunci yang tidak diisi dibaca dari
        host, jadi hasilnya beda antara runner macOS dan Linux. Verdict guard
        tidak boleh bergantung OS penjalan."""
        keys = set(default_environment())
        for label, environment in PLATFORMS.items():
            self.assertEqual(set(environment), keys,
                             f"{label}: kunci marker tidak lengkap, host akan membocor")

    def test_marker_never_keys_on_platform_machine(self):
        """`platform_machine == "arm64"` persis yang membuat Intel Mac/Windows
        0-match. Marker boleh membedakan platform, tidak boleh mempersempit
        arsitektur di dalam platform yang sama."""
        pins, _, _ = parsed_requirements()
        for name, _, marker in pins:
            if name in ("torch", "torchvision"):
                self.assertNotIn("platform_machine", marker,
                                 f"{name}: marker mempersempit arsitektur -> 0-match senyap")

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
        recorded = json.loads(GOLDEN_SVM.read_text(encoding="utf-8"))["recorded_with"]["scikit_learn"]
        self.assertEqual(
            sklearn_specs[0], f"=={recorded}",
            f"pin scikit-learn != versi artefak {recorded} (drift = angka bergeser tanpa tes merah)",
        )


    def test_numpy_pandas_bounded_below_three(self):
        """Batas atas eksplisit meski `streamlit==1.50.0` sudah menutupnya
        transitif (`pandas<3,>=1.4.0`, `numpy<3,>=1.23`): pertahanan saat pin
        streamlit di-bump, plus dokumentasi ABI numpy 2 untuk sklearn 1.6.1."""
        pins, _, _ = parsed_requirements()
        for name in ("numpy", "pandas"):
            specs = [spec for pkg, spec, _ in pins if pkg == name]
            self.assertEqual(len(specs), 1, f"{name} harus muncul sekali, bukan range ganda")
            requirement = Requirement(specs[0])
            self.assertIn("<3", str(requirement.specifier),
                          f"{name}: tanpa batas atas -> numpy 3 bisa menyelinap saat bump")
            self.assertIn(">=2", str(requirement.specifier))

    def test_golden_has_numpy_assertion(self):
        """Header golden memuat `numpy`, jadi harus ada asersi yang memakainya --
        kalau tidak, angka itu cuma hiasan."""
        source = (ROOT / "tests" / "test_svm_golden.py").read_text(encoding="utf-8")
        self.assertIn('recorded_with"]["numpy"]', source,
                      "numpy direkam di header tapi tidak di-assert = 'observed, not gated'")


class TestWheelInventoryMatchesClaims(unittest.TestCase):
    """Klaim README soal platform/interpreter harus punya data, bukan paragraf.
    Sumber: `scripts/record_dependency_metadata.py` (PyPI JSON, direkam)."""

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(GOLDEN_DEPS.read_text(encoding="utf-8"))["packages"]

    def test_darwin_arm64_resolvable_every_package(self):
        for name in ("torch", "torchvision", "scikit-learn"):
            self.assertGreater(self.data[name]["macos_arm64_wheels"], 0,
                               f"{name}: tidak ada wheel macOS arm64 -> pin macOS bohong")

    def test_intel_mac_has_no_torch_wheel(self):
        """README: Intel Mac tidak didukung. Yang membuatnya gagal keras adalah
        ketiadaan wheel ini, bukan marker."""
        self.assertEqual(self.data["torch"]["macos_x86_64_wheels"], 0)
        readme = README.read_text(encoding="utf-8")
        self.assertIn("Apple Silicon", readme)
        self.assertIn("macOS 14+", readme)

    def test_windows_gets_installable_pins(self):
        for name in ("torch", "torchvision"):
            self.assertGreater(self.data[name]["win_amd64_wheels"], 0,
                               "`sys_platform != \"linux\"` tidak akan resolve di Windows")

    def test_readme_interpreter_claim_backed_by_wheels(self):
        """3.11-3.13 didukung, 3.14 tidak. Pemblokir 3.14 adalah **wheel
        scikit-learn** (`cp314 = 0`, hanya sdist), bukan `Requires-Python`:
        spesifier torchvision `!=3.14.1,>=3.10` hanya mengecualikan satu patch,
        3.14.0 lolos."""
        for tag in ("311", "312", "313"):
            for name in ("torch", "torchvision", "scikit-learn"):
                info = self.data[name]
                self.assertGreater(
                    info["cpython_wheels"][f"cp{tag}"] + info["pure_python_wheels"], 0,
                    f"{name}: tanpa wheel cp{tag} -> build dari sumber di Cloud",
                )

        unsupported = [name for name, info in self.data.items()
                       if info["cpython_wheels"]["cp314"] + info["pure_python_wheels"] == 0]
        self.assertEqual(unsupported, ["scikit-learn"],
                         "pemblokir 3.14 berubah: periksa pin + README, atau rekam golden baru")
        self.assertTrue(self.data["scikit-learn"]["sdist_available"],
                        "sklearn cp314 absen: satu-satunya jalan install adalah sdist")
        self.assertTrue(
            SpecifierSet(self.data["torchvision"]["requires_python"]).contains("3.14.0"),
            "bila torchvision berhenti mengizinkan 3.14.0, pemblokirnya bukan lagi sklearn",
        )
        self.assertIn("tidak ke 3.14", README.read_text(encoding="utf-8"))


class TestNoFakeInterpreterPin(unittest.TestCase):
    def test_no_runtime_txt_or_python_version(self):
        for name in ("runtime.txt", ".python-version"):
            self.assertFalse(
                (ROOT / name).exists(),
                f"{name} tidak dibaca Community Cloud; pin lewat Advanced settings + README",
            )

    def test_readme_states_manual_step(self):
        readme = README.read_text(encoding="utf-8")
        self.assertIn("Advanced settings", readme)
        self.assertIn("Apple Silicon", readme, "wheel torch 2.15.0 tidak ada untuk Intel")


if __name__ == "__main__":
    unittest.main()
