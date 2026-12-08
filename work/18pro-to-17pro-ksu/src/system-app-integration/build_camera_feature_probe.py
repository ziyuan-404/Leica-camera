#!/usr/bin/env python3
"""Reuse original gate guards without executing its one-gate installer."""
from pathlib import Path
import sys

source = Path(__file__).resolve().parent
gate = (source / "camera_gate_probe.js").read_text()
marker = "if (typeof Java === 'undefined' || !Java.available) {"
assert gate.count(marker) == 1, "gate bootstrap changed; inspect before composing"
prefix, _ = gate.split(marker, 1)
assert prefix.count("function install() {") == 1, "gate installer declaration changed"
for name in ["checkTarget", "sha256", "processName", "selectedFeature"]:
    assert f"function {name}(" in prefix, f"missing gate helper: {name}"
feature = (source / "camera_feature_probe.js").read_text()
assert feature.count(marker) == 1 and feature.count("function install() {") == 1
Path(sys.argv[1]).write_text(prefix + "\n" + feature)
print("Built one script from unmodified gate helper prefix and feature probe")
