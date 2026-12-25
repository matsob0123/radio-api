"""Verify matching application, Home Assistant, image and documentation versions."""
import ast
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
version = (root / "VERSION").read_text().strip()
assert re.fullmatch(r"\d+\.\d+\.\d+", version), "Invalid release version"
module = ast.parse((root / "radio_api/server.py").read_text())
server_version = next(ast.literal_eval(node.value) for node in module.body if isinstance(node, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "VERSION" for t in node.targets))
checks = {
    "server.py": server_version == version,
    "config.yaml": f'version: "{version}"' in (root/"radio_api/config.yaml").read_text(),
    "Dockerfile": f'org.opencontainers.image.version="{version}"' in (root/"radio_api/Dockerfile").read_text(),
    "README.md": f"**Version:** {version}" in (root/"README.md").read_text(),
    "CHANGELOG.md": f"## [{version}]" in (root/"CHANGELOG.md").read_text(),
    "add-on CHANGELOG.md": f"# {version}" in (root/"radio_api/CHANGELOG.md").read_text(),
}
if len(sys.argv) > 1:
    checks["release tag"] = sys.argv[1] == "v" + version
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISMATCH'}")
if not all(checks.values()):
    raise SystemExit(1)
