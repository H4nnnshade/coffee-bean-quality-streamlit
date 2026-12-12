"""Bandingkan dua output `pytest -rf` dan tulis baseline kegagalan.

Kenapa tidak `diff` baris mentah: baris `-rf` membawa pesan setelah ` - `
(`AssertionError: 12.0 != 11.9`), path, dan versi library, jadi diff baris penuh
menghasilkan selisih palsu untuk node ID yang sama. Skrip ini memotong pada
` - `, menormalkan `SUBFAILED` ke node parent, lalu membandingkan himpunan.

Contoh:

    # rekam baseline interpreter lama
    .venv/bin/python -m pytest -q -rf --tb=no > /tmp/py39.txt
    python scripts/compare_failures.py --record /tmp/py39.txt \
        --out tests/known_failures_py312.txt \
        --meta python=3.9.6 --meta pytest=8.4.2 --meta torch=2.8.0

    # bandingkan 3.12 terhadap baseline
    python scripts/compare_failures.py --baseline tests/known_failures_py312.txt \
        --candidate /tmp/py312.txt
"""

import argparse
import pathlib
import re
import sys

LINE_RE = re.compile(r"^(FAILED|ERROR|SUBFAILED)\s+(.+)$")
HEADER_PREFIX = "# "


def _strip_message(rest):
    node = rest.split(" - ", 1)[0].strip()
    if node.startswith("(") and ")" in node:
        node = node[1:node.index(")")]
    return node.strip()


def normalize(node, kind):
    """`SUBFAILED` subtest -> node parent, karena parent-nya tidak dilaporkan
    sebagai FAILED di pytest 9.x (di 8.4.2 dilipat ke parent)."""
    if kind == "SUBFAILED" and "[" in node:
        return node.split("[", 1)[0]
    return node


def parse(text):
    """Himpunan node ID gagal dari output `-rf` (FAILED/ERROR/SUBFAILED)."""
    found = set()
    for raw in text.splitlines():
        match = LINE_RE.match(raw.strip())
        if match:
            found.add(normalize(_strip_message(match.group(2)), match.group(1)))
    return found


def write_baseline(nodes, meta, out):
    lines = [f"{HEADER_PREFIX}{key}: {value}" for key, value in meta.items()]
    lines.append(f"{HEADER_PREFIX}count: {len(nodes)}")
    lines.append("")
    lines.extend(sorted(nodes))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def read_baseline(path):
    nodes, meta = set(), {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(HEADER_PREFIX):
            key, _, value = line[len(HEADER_PREFIX):].partition(":")
            meta[key.strip()] = value.strip()
            continue
        nodes.add(line)
    return nodes, meta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=pathlib.Path, help="output -rf yang direkam jadi baseline")
    parser.add_argument("--baseline", type=pathlib.Path, help="berkas baseline (atau -rf) pembanding")
    parser.add_argument("--candidate", type=pathlib.Path, help="output -rf kandidat")
    parser.add_argument("--out", type=pathlib.Path, help="tujuan penulisan baseline")
    parser.add_argument("--meta", action="append", default=[], metavar="KEY=VALUE")
    args = parser.parse_args(argv)

    if args.record:
        nodes = parse(args.record.read_text(encoding="utf-8", errors="replace"))
        meta = dict(item.split("=", 1) for item in args.meta)
        out = args.out or pathlib.Path("tests/known_failures.txt")
        write_baseline(nodes, meta, out)
        print(f"recorded {len(nodes)} nodes -> {out}")
        for node in sorted(nodes):
            print(f"  {node}")
        return 0

    if not (args.baseline and args.candidate):
        parser.error("butuh --record/--out, atau --baseline + --candidate")

    if args.baseline.suffix in (".txt",) and args.baseline.read_text(encoding="utf-8").startswith(HEADER_PREFIX):
        baseline, meta = read_baseline(args.baseline)
    else:
        baseline, meta = parse(args.baseline.read_text(encoding="utf-8", errors="replace")), {}
    candidate = parse(args.candidate.read_text(encoding="utf-8", errors="replace"))

    only_base = sorted(baseline - candidate)
    only_cand = sorted(candidate - baseline)
    print(f"baseline={len(baseline)} candidate={len(candidate)} shared={len(baseline & candidate)}")
    if meta:
        print("baseline meta: " + ", ".join(f"{k}={v}" for k, v in meta.items()))
    print(f"only in baseline ({len(only_base)}):")
    for node in only_base:
        print(f"  - {node}")
    print(f"only in candidate ({len(only_cand)}):")
    for node in only_cand:
        print(f"  + {node}")
    return 0 if not only_cand else 1


if __name__ == "__main__":
    sys.exit(main())
