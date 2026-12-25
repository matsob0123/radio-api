import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "radio_api"))
from tls_setup import ensure_certificate, AIRABLE_HOST, ASSETS_HOST


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is not installed")
class AutomaticTLS(unittest.TestCase):
    def test_create_and_reuse_valid_pair(self):
        with tempfile.TemporaryDirectory() as d:
            cert, key = ensure_certificate(Path(d), key_bits=2048, days=30)
            self.assertTrue(cert.is_file() and key.is_file())
            pem_before = cert.read_bytes(), key.read_bytes()
            details = subprocess.check_output(["openssl", "x509", "-in", str(cert), "-noout", "-subject", "-ext", "subjectAltName"], text=True)
            self.assertIn("DNS:" + AIRABLE_HOST, details)
            self.assertIn("DNS:" + ASSETS_HOST, details)
            if os.name == "posix":
                self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(str(cert), str(key))
            self.assertEqual(ensure_certificate(Path(d)), (cert, key))
            self.assertEqual((cert.read_bytes(), key.read_bytes()), pem_before)

    def test_incomplete_pair_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            tls = Path(d) / "tls"
            tls.mkdir()
            key = tls / "key.pem"
            key.write_text("existing data")
            with self.assertRaises(ValueError):
                ensure_certificate(Path(d))
            self.assertEqual(key.read_text(), "existing data")


if __name__ == "__main__":
    unittest.main()
