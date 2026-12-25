"""Private, persistent self-signed TLS for local Airable receiver compatibility."""
from __future__ import annotations

import logging
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile

LOG = logging.getLogger("radio-api")
AIRABLE_HOST = "airable.wifiradiofrontier.com"
ASSETS_HOST = "assets.wifiradiofrontier.com"


def ensure_certificate(data_dir: Path, *, key_bits: int = 4096, days: int = 3650) -> tuple[Path, Path]:
    """Generate only if both files are absent; never replace the user's key."""
    directory = Path(data_dir) / "tls"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("TLS data directory must be a real directory")
    if os.name == "posix":
        directory.chmod(0o700)
    certificate = directory / "cert.pem"
    key = directory / "key.pem"
    if certificate.is_symlink() or key.is_symlink():
        raise ValueError("Automatic TLS certificate paths must not be symlinks")

    if certificate.exists() or key.exists():
        if not (certificate.is_file() and key.is_file()):
            raise ValueError("Incomplete TLS pair in the data directory; restore both files or back them up and remove both to regenerate")
        validate_pair(certificate, key)
        if os.name == "posix":
            key.chmod(0o600)
        LOG.info("Using existing automatic TLS certificate")
        return certificate, key

    openssl = shutil.which("openssl")
    if not openssl:
        raise RuntimeError("OpenSSL is required to generate a TLS certificate (bundled in Docker and Home Assistant)")
    # Generate into a mode-0700 directory on the same filesystem. Only complete,
    # matching pairs become active. Never print key contents or subprocess output.
    with tempfile.TemporaryDirectory(prefix=".generate-", dir=directory) as tmp:
        tmp_cert = Path(tmp) / "cert.pem"
        tmp_key = Path(tmp) / "key.pem"
        args = [
            openssl, "req", "-x509", "-newkey", f"rsa:{key_bits}",
            "-sha256", "-days", str(days), "-nodes",
            "-subj", f"/CN={AIRABLE_HOST}",
            "-addext", f"subjectAltName=DNS:{AIRABLE_HOST},DNS:{ASSETS_HOST}",
            "-addext", "basicConstraints=critical,CA:FALSE",
            "-addext", "extendedKeyUsage=serverAuth",
            "-keyout", str(tmp_key), "-out", str(tmp_cert),
        ]
        try:
            subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("OpenSSL certificate generation failed") from exc
        validate_pair(tmp_cert, tmp_key)
        if os.name == "posix":
            tmp_key.chmod(0o600)
            tmp_cert.chmod(0o644)
        # With one service instance per data volume, these atomic renames preserve
        # completed files; an interrupted partial pair fails closed on next startup.
        os.replace(tmp_key, key)
        os.replace(tmp_cert, certificate)
    LOG.info("Generated automatic self-signed TLS certificate for both Airable hostnames")
    return certificate, key


def validate_pair(certificate: Path, key: Path) -> None:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(certificate), str(key))
