#!/usr/bin/env python3
"""Check the actual shell cache exporter with private/unknown fixture fields."""
from pathlib import Path
import subprocess
import tempfile

source = Path(__file__).resolve().parents[2] / "leica-moment-nezha28/ksu_diagnostics.sh"
script = source.read_text()
start = script.index("   for key in is_legend_available ")
end = script.index("   done", start) + len("   done")
with tempfile.TemporaryDirectory() as folder:
    fixture = Path(folder) / "cache.xml"
    fixture.write_text('<map><string name="account">PRIVATE_ACCOUNT</string>'
                       '<boolean name="is_legend_available" value="false" />'
                       '<boolean name="is_xm_legend_available" value="true" />'
                       '<string name="uri">PRIVATE_URI</string></map>')
    result = subprocess.check_output(["sh", "-c", script[start:end]], text=True,
                                     env={"cache": str(fixture), "PATH": "/usr/bin:/bin"})
    assert result == "is_legend_available=false\nis_xm_legend_available=true\n", result
    fixture.write_text('<map><string name="account">PRIVATE_ACCOUNT</string>'
                       '<boolean name="is_legend_available" value="unknown" /></map>')
    assert subprocess.check_output(["sh", "-c", script[start:end]], text=True,
                                   env={"cache": str(fixture), "PATH": "/usr/bin:/bin"}) == "is_legend_available=missing_or_invalid\nis_xm_legend_available=missing_or_invalid\n"
print("Gallery capability exporter privacy check passed")

assert script.count("LeicaGalleryEntry:I") == 3
assert "gallery-photo-classification.txt" in script
assert "--gallery" in script
