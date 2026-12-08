#!/usr/bin/env python3
"""Compose exact original gate helpers with one independent EXIF-object hook."""
import hashlib
from pathlib import Path
import sys

source = Path(__file__).resolve().parent
gate_bytes = (source / "camera_gate_probe.js").read_bytes()
assert hashlib.sha256(gate_bytes).hexdigest() == "d4275be55845ff600cb3a302e9215f83ffbc30595f1e5f23ac5da17709b5710d", "guard changed; review before composing"
gate = gate_bytes.decode()
marker = "function install() {"
assert gate.count(marker) == 1
prefix = gate.split(marker, 1)[0]
for name in ("checkTarget", "sha256", "processName"):
    assert f"function {name}(" in prefix
probe = (source / "photo_identity_probe.js").read_text()
assert "function installPhotoIdentity() {" in probe
assert "gate.implementation" not in prefix + probe and "owner.O" not in prefix + probe
output = Path(sys.argv[1])
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(prefix + "\n" + probe)
print(f"Built independent identity probe; SHA256={hashlib.sha256(output.read_bytes()).hexdigest()}")
