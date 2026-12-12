"""Kontrak keamanan server: handshake WebSocket lintas-origin.

Kenapa ada di repo ini:

    `.streamlit/config.toml` sempat berisi `enableCORS = false` +
    `enableXsrfProtection = false`. Kombinasi itu membuat
    `routes.allow_all_cross_origin_requests()` selalu `True`
    (`streamlit/web/server/routes.py`), sehingga
    `browser_websocket_handler.check_origin()` meloloskan origin apa pun:
    halaman pihak ketiga bisa membuka sesi `/_stcore/stream` di browser korban.

Peringatan "enableCORS is being overridden to 'true'" di `config.py` hanya
`logger.warning` -- tidak ada mutasi nilai, jadi bukan jaring pengaman.

Yang dijaga berkas ini (statis, bukan pengganti uji handshake nyata di
`tests/test_server_handshake.py`):

    enableCORS = true            -> 403 untuk Origin asing (satu-satunya yang menutup)
    enableXsrfProtection = true  -> token cookie + X-Xsrftoken pada upload

`enableXsrfProtection = true` sendirian TIDAK menutup CSWSH: dengan
`enableCORS = false`, handshake tetap `101 Switching Protocols`.
"""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".streamlit" / "config.toml"


def server_section(path=CONFIG):
    """(key, value) di blok `[server]`, nilai dipertahankan sebagai teks."""
    out = {}
    in_server = False
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            in_server = line[1:-1].strip() == "server"
            continue
        if in_server and "=" in line:
            key, value = line.split("=", 1)
            out[key.strip()] = value.strip()
    return out


class TestCrossOriginHandshakeClosed(unittest.TestCase):
    def test_cors_is_enabled(self):
        cfg = server_section()
        self.assertIn("enableCORS", cfg)
        self.assertEqual(
            cfg["enableCORS"], "true",
            "enableCORS=false meloloskan handshake Origin asing (allow_all_cross_origin_requests)",
        )

    def test_xsrf_protection_is_enabled(self):
        cfg = server_section()
        self.assertEqual(cfg.get("enableXsrfProtection"), "true",
                         "XSRF token hilang dari upload handler")

    def test_both_must_be_enabled_together(self):
        """Jangan longgarkan salah satu: enableCORS=true saja sudah menutup 403,
        tapi tanpa XSRF token upload tidak membawa `X-Xsrftoken`."""
        cfg = server_section()
        self.assertEqual(
            (cfg.get("enableCORS"), cfg.get("enableXsrfProtection")),
            ("true", "true"),
            "kedua flag wajib true; menyalakan XSRF saja tidak menutup handshake",
        )


if __name__ == "__main__":
    unittest.main()
