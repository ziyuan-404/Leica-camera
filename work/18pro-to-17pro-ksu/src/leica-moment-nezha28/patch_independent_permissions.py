"""Keep local photography permission checks; remove the stock-only CTA jump."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[2] / 'src/leica-camera-independent'
path = ROOT / 'AndroidManifest.xml'
A = '{http://schemas.android.com/apk/res/android}'
ET.register_namespace('android', A[1:-1])
tree = ET.parse(path)
assert tree.getroot().get('package') == 'com.kobbin.leicacamera'
for item in list(tree.getroot().findall('uses-permission')):
    if item.get(A+'name') in ('android.permission.INTERNET', 'android.permission.RECORD_AUDIO', 'android.permission.READ_MEDIA_AUDIO', 'android.permission.READ_MEDIA_VIDEO'):
        tree.getroot().remove(item)
tree.write(path, encoding='utf-8', xml_declaration=True)
path = ROOT / 'smali/com/android/camera/Camera.smali'
text = path.read_text()
match = re.search(r'(?ms)^\.method public final zr\(ZZ\)V\n.*?^\.end method', text)
assert match
body = match.group()
old = '    :cond_9\n    invoke-static {}, LSh/c;->c()Z\n\n    move-result v1\n\n    if-nez v1, :cond_b'
new = '    :cond_9\n    # Local-only independent App: no stock CTA, no synthetic consent callback.\n    goto/16 :cond_b'
if old in body:
    assert body.count(old) == 1
    changed = body.replace(old,new)
    text = text[:match.start()] + changed + text[match.end():]
    path.write_text(text)
else:
    assert new in body
assert 'android.permission.CAMERA' in (ROOT/'AndroidManifest.xml').read_text()
assert 'android.permission.INTERNET' not in (ROOT/'AndroidManifest.xml').read_text()
assert new in path.read_text()
# Consent/analytics gate remains exactly the source implementation.
source = ROOT.parent/'nezha28-camera-decoded/smali_classes5/Sh/c.smali'
assert source.read_bytes() == (ROOT/'smali_classes5/Sh/c.smali').read_bytes()
print('PASS: offline manifest; stock CTA jump removed only at Camera gate; consent unchanged')

# Neither retained mode records audio/video; remove those mandatory requests.
permissions = ROOT / 'smali/H6/d.smali'
text = permissions.read_text()
match = re.search(r'(?ms)^\.method static constructor <clinit>\(\)V\n.*?^\.end method', text)
assert match
body = match.group()
marker = '    # Independent still-photo permission set.'
if marker not in body:
    removal = marker + '\n'
    for field in ['d', 'e', 'f']:
        removal += f'    sget-object v0, LH6/d;->{field}:Ljava/util/ArrayList;\n'
        for name in ['RECORD_AUDIO', 'READ_MEDIA_AUDIO', 'READ_MEDIA_VIDEO']:
            removal += f'    const-string v1, "android.permission.{name}"\n    invoke-virtual {{v0, v1}}, Ljava/util/ArrayList;->remove(Ljava/lang/Object;)Z\n'
    changed = body.replace('    return-void', removal + '\n    return-void')
    text = text[:match.start()] + changed + text[match.end():]
    permissions.write_text(text)
assert marker in permissions.read_text()
assert 'android.permission.RECORD_AUDIO' not in (ROOT/'AndroidManifest.xml').read_text()
print('PASS: camera/photos remain; unused audio/video permission requests removed')
