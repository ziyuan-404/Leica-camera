"""Check the adapter's paired watermark IDs against the exact original APK."""
import hashlib
from pathlib import Path
import re
import json
import zipfile

root = Path(__file__).resolve().parents[2]
apk = root / 'evidence/leica-moment-nezha28/resume-20261010/ksu110/module/original-camera.apk'
assert hashlib.sha256(apk.read_bytes()).hexdigest() == 'a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0'
source = (root / 'src/system-app-integration/lsposed/LeicaFlavor.java').read_text()
method = source.split('static String watermarkVariant(', 1)[1].split('static void installNezhaWatermarks', 1)[0]
short_ids, long_ids = [re.findall(r'"(\d+)"', row) for row in re.findall(r'Arrays.asList\(([^)]+)\)', method)]
assert len(short_ids) == len(long_ids) == 8
assert '.length()>17' in method
with zipfile.ZipFile(apk) as archive:
    templates = {}
    for name in archive.namelist():
        if re.fullmatch(r'assets/watermarks/[^/]+/\d+/config.json', name):
            metadata = json.loads(archive.read(name))['metadata']
            templates[metadata['id']] = (name.split('/')[2], metadata)
    for short, long in zip(short_ids, long_ids):
        group, a = templates[short]
        other_group, b = templates[long]
        assert group == other_group
        assert a['limitation']['name_length_limitation'] == [0, 17]
        assert b['limitation']['name_length_limitation'] == [17, 100]
        assert a['description'] == b['description'], (short, long)
print('PASS: eight original style families and exact 17-character boundary; frozen signed Camera')
