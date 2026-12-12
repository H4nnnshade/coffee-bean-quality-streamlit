"""Rekam metadata wheel dari PyPI JSON API (manual, maintainer-only).

Kenapa direkam, bukan di-query saat tes: suite tidak boleh butuh jaringan. Yang
direkam adalah **fakta yang menentukan apakah pin bisa di-install**: `Requires-Python`
dan sebaran wheel per tag CPython. Tanpa ini, klaim README "aman ke 3.13, tidak ke
3.14" hanya paragraf.

Pakai:

    python scripts/record_dependency_metadata.py
    git diff tests/golden/dependency_metadata.json   # review manual

Naikkan versi di PINNED saat pin di requirements.txt berubah.
"""

import json
import pathlib
import urllib.request

PINNED = {"torch": "2.15.0", "torchvision": "0.29.2", "scikit-learn": "1.6.1"}
TAGS = ("cp311", "cp312", "cp313", "cp314")
OUT = pathlib.Path(__file__).resolve().parents[1] / "tests" / "golden" / "dependency_metadata.json"


def fetch(package, version):
    url = f"https://pypi.org/pypi/{package}/{version}/json"
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def summarise(package, version):
    payload = fetch(package, version)
    files = [item["filename"] for item in payload["urls"]]
    wheels = [name for name in files if name.endswith(".whl")]
    return {
        "version": version,
        "requires_python": payload["info"]["requires_python"],
        "wheel_count": len(wheels),
        "sdist_available": any(name.endswith(".tar.gz") for name in files),
        "cpython_wheels": {tag: sum(1 for name in wheels if tag in name) for tag in TAGS},
        "pure_python_wheels": sum(1 for name in wheels if "py3-none" in name),
        "macos_arm64_wheels": sum(1 for name in wheels if "macosx" in name and "arm64" in name),
        "macos_x86_64_wheels": sum(1 for name in wheels if "macosx" in name and "x86_64" in name),
        "win_amd64_wheels": sum(1 for name in wheels if "win_amd64" in name),
    }


def main():
    data = {"source": "https://pypi.org/pypi/<package>/<version>/json",
            "packages": {name: summarise(name, ver) for name, ver in PINNED.items()}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
    for name, info in data["packages"].items():
        print(f"  {name} {info['version']} requires_python={info['requires_python']!r} "
              f"wheels={info['wheel_count']} cpython={info['cpython_wheels']} "
              f"pure={info['pure_python_wheels']} mac_x86={info['macos_x86_64_wheels']}")


if __name__ == "__main__":
    main()
