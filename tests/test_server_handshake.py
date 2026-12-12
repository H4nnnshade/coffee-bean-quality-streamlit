"""Tes integrasi handshake WebSocket: satu-satunya bukti yang mengikat perilaku.

`tests/test_server_security_config.py` hanya membaca berkas. Server yang sama
persis tetap menerima `Origin: http://evil.example` bila config ditimpa
environment variable (`STREAMLIT_SERVER_ENABLE_CORS=false`), dan guard statis
itu tetap hijau -- hijau palsu. Tes ini menutup kelas tersebut: ia menyalakan
server sungguhan lalu mengirim header upgrade mentah.

Jalankan eksplisit (boot server ~1-10s):

    RUN_HANDSHAKE_TEST=1 .venv/bin/python -m pytest tests/test_server_handshake.py -q

Tanpa env tersebut tes di-skip agar suite harian tetap cepat.

Kebijakan origin yang diukur (bukan diasumsikan):

    http://evil.example           -> 403   (yang ditutup PR ini)
    Origin: null                  -> 403
    http://localhost.evil.example -> 403
    http://localhost:<port>       -> 101
    http://127.0.0.1:<port>       -> 101   (loopback, jangan sampai 403 di proxy)
    https://localhost:<port>      -> 101

Dua varian yang sengaja tetap 101 dan BUKAN bug: `http://localhost:<port-lain>`
(`is_url_from_allowed_origins` membandingkan host, bukan port) dan request
tanpa header `Origin` sama sekali (klien non-browser; browser selalu mengirim).
"""

import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENABLED = os.environ.get("RUN_HANDSHAKE_TEST") == "1"
FOREIGN_ORIGIN = "http://evil.example"
KEY = "dGhlIHNhbXBsZSBub25jZQ=="
BOOT_TIMEOUT = 120.0


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_health(port, timeout=BOOT_TIMEOUT):
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/_stcore/health"
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200 and resp.read().strip().lower() == b"ok":
                    return True
        except Exception as exc:  # server belum listen / masih boot
            last = exc
        time.sleep(0.4)
    raise AssertionError(f"server tidak pernah sehat di :{port} ({last})")


def handshake_status(port, origin):
    """Status HTTP pertama untuk upgrade WebSocket ke /_stcore/stream.

    `origin=None` mengirim request tanpa header `Origin` (klien non-browser).
    """
    lines = [
        "GET /_stcore/stream HTTP/1.1",
        f"Host: 127.0.0.1:{port}",
    ]
    if origin is not None:
        lines.append(f"Origin: {origin}")
    lines += [
        "Connection: Upgrade",
        "Upgrade: websocket",
        "Sec-WebSocket-Version: 13",
        f"Sec-WebSocket-Key: {KEY}",
        "",
        "",
    ]
    request = "\r\n".join(lines)
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        sock.sendall(request.encode("ascii"))
        raw = sock.recv(256)
    return int(raw.split(b"\r\n", 1)[0].split(b" ")[1])


@unittest.skipUnless(ENABLED, "set RUN_HANDSHAKE_TEST=1 untuk menjalankan tes integrasi")
class TestWebSocketOriginPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        env = dict(os.environ)
        # Buang override yang bisa menimpa config.toml: tes harus mengukur
        # berkas repo, bukan variabel lingkungan milik mesin ini.
        for key in (
            "STREAMLIT_SERVER_ENABLE_CORS",
            "STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION",
            "STREAMLIT_SERVER_HEADLESS",
        ):
            env.pop(key, None)
        env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
        cls.proc = subprocess.Popen(
            [
                sys.executable, "-m", "streamlit", "run", "app.py",
                "--server.port", str(cls.port),
                "--server.headless", "true",
                "--browser.gatherUsageStats", "false",
            ],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_health(cls.port)
        except Exception:
            cls.proc.terminate()
            out = cls.proc.communicate(timeout=15)[0].decode("utf-8", "replace")
            raise AssertionError(f"server gagal boot:\n{out[-2000:]}")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            cls.proc.kill()

    def test_foreign_origin_is_rejected(self):
        status = handshake_status(self.port, FOREIGN_ORIGIN)
        self.assertEqual(
            status, 403,
            f"Origin asing diterima ({status}); enableCORS=false mengembalikan CSWSH",
        )

    def test_null_and_lookalike_origins_are_rejected(self):
        for origin in ("null", "http://localhost.evil.example"):
            with self.subTest(origin=origin):
                self.assertEqual(handshake_status(self.port, origin), 403)

    def test_same_origin_is_accepted(self):
        status = handshake_status(self.port, f"http://localhost:{self.port}")
        self.assertEqual(status, 101, "origin sendiri harus tetap 101 (app tidak boleh mati)")

    def test_loopback_variants_are_accepted(self):
        """Proxy/Cloud bisa memakai 127.0.0.1 atau https; 403 di sini = regresi produksi."""
        for origin in (f"http://127.0.0.1:{self.port}", f"https://localhost:{self.port}"):
            with self.subTest(origin=origin):
                self.assertEqual(handshake_status(self.port, origin), 101)


if __name__ == "__main__":
    unittest.main()
