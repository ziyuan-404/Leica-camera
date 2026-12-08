"""Prepare an isolated source-App copy; never install or change the system camera.

This is an integration candidate, not a completed camera. Native session isolation
and the two-mode UI still need real-device verification before release.
"""
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'src/nezha28-camera-decoded'
DEST = ROOT / 'src/leica-camera-independent'
PACKAGE = 'com.kobbin.leicacamera'
A = '{http://schemas.android.com/apk/res/android}'
ET.register_namespace('android', A[1:-1])


def prepare():
    if DEST.exists():
        raise SystemExit('Candidate already exists; preserve it and review changes in place.')
    shutil.copytree(SOURCE, DEST)
    path = DEST / 'AndroidManifest.xml'
    tree = ET.parse(path)
    manifest = tree.getroot()
    app = manifest.find('application')
    manifest.set('package', PACKAGE)
    for item in list(manifest.findall('original-package')):
        manifest.remove(item)
    mapping = {'com.android.camera': PACKAGE}
    for item in manifest.findall('permission'):
        old = item.get(A + 'name')
        mapping[old] = PACKAGE + '.permission.' + old.rsplit('.', 1)[1]
    strings = ET.parse(DEST / 'res/values/strings.xml').getroot()
    values = {n.get('name'): n.text for n in strings}
    for provider in app.findall('provider'):
        old = provider.get(A + 'authorities')
        if old.startswith('@string/'):
            old = values[old.split('/')[-1]]
        new = PACKAGE + '.provider.' + provider.get(A + 'name')
        mapping[old] = new
        provider.set(A + 'authorities', new)
        provider.set(A + 'exported', 'false')
    for node in manifest.iter():
        for key, value in list(node.attrib.items()):
            # Class names must retain their source identities for JNI/reflection.
            if node.tag in ('permission', 'uses-permission') or key in (A + 'permission', A + 'readPermission', A + 'writePermission'):
                node.set(key, mapping.get(value, value))
        affinity = node.get(A + 'taskAffinity')
        if affinity:
            node.set(A + 'taskAffinity', PACKAGE + '.' + affinity.rsplit('.', 1)[-1])
    for component in app:
        if component.tag not in ('activity', 'activity-alias', 'receiver', 'service', 'provider'):
            continue
        launcher = component.get(A + 'name') == 'com.android.camera.Camera'
        component.set(A + 'exported', 'true' if launcher else 'false')
        for intent in list(component.findall('intent-filter')):
            component.remove(intent)
        if launcher:
            intent = ET.SubElement(component, 'intent-filter')
            ET.SubElement(intent, 'action', {A + 'name': 'android.intent.action.MAIN'})
            ET.SubElement(intent, 'category', {A + 'name': 'android.intent.category.LAUNCHER'})
            component.set(A + 'label', 'Leica camera')
            component.set(A + 'icon', '@mipmap/ic_launcher')
    app.set(A + 'label', 'Leica camera')
    app.set(A + 'icon', '@mipmap/ic_launcher')
    app.set(A + 'roundIcon', '@mipmap/ic_launcher')
    tree.write(path, encoding='utf-8', xml_declaration=True)
    changed = []
    for path in list(DEST.glob('smali*/**/*.smali')) + list((DEST / 'res').glob('**/*.xml')):
        text = path.read_text()
        original = text
        for old, new in mapping.items():
            text = text.replace('"' + old + '"', '"' + new + '"')
            text = text.replace('>' + old + '<', '>' + new + '<')
            text = text.replace('content://' + old + '/', 'content://' + new + '/')
            text = text.replace('content://' + old + '"', 'content://' + new + '"')
        text = re.sub(r'(<string name="fu6">).*?(</string>)', r'\1Leica camera\2', text)
        if text != original:
            path.write_text(text)
            changed.append(str(path.relative_to(DEST)))
    branding = ROOT / 'src/system-app-integration/lsposed/branding/res'
    shutil.copytree(branding, DEST / 'res', dirs_exist_ok=True)
    for asset in branding.rglob('*.xml'):
        target = DEST / 'res' / asset.relative_to(branding)
        target.write_text(target.read_text().replace('leica_red', 'leica_launcher_red'))
    check(DEST)
    report = {'package': PACKAGE, 'status': 'namespace candidate; two-mode UI/native integration incomplete', 'mapping': mapping, 'changed': changed}
    (DEST / 'independent-preparation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({'package': PACKAGE, 'changed_files': len(changed), 'check': 'PASS'}))


def check(root):
    manifest = ET.parse(root / 'AndroidManifest.xml').getroot()
    assert manifest.get('package') == PACKAGE
    assert manifest.get(A + 'sharedUserId') is None
    app = manifest.find('application')
    assert app.get(A + 'name') == 'com.android.camera.CameraAppImpl'
    authorities = [n.get(A + 'authorities') for n in app.findall('provider')]
    assert len(set(authorities)) == len(authorities)
    assert all(n.startswith(PACKAGE + '.') for n in authorities)
    exported = [n for n in app if n.get(A + 'exported') == 'true']
    assert len(exported) == 1 and exported[0].get(A + 'name') == 'com.android.camera.Camera'
    filters = app.findall('.//intent-filter')
    assert len(filters) == 1
    assert filters[0].find('action').get(A + 'name') == 'android.intent.action.MAIN'
    assert app.get(A + 'label') == 'Leica camera'


if __name__ == '__main__':
    import sys
    if '--check' in sys.argv:
        check(DEST)
        print('PASS: independent package, unique authorities, one launcher, no exported stock handlers')
    else:
        prepare()
