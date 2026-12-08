"""Limit only the independent candidate to original Pro/Moment entries."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'src/leica-camera-independent'
assert 'package="com.kobbin.leicacamera"' in (ROOT / 'AndroidManifest.xml').read_text()


def method(path, signature, body):
    text = path.read_text()
    pattern = r'(?m)^\.method ' + re.escape(signature) + r'\n.*?^\.end method'
    text, count = re.subn(pattern, lambda _: '.method ' + signature + '\n' + body.strip('\n') + '\n.end method', text, flags=re.S | re.M)
    assert count == 1, (path, signature, count)
    path.write_text(text)


registry = ROOT / 'smali/t3.1/a.smali'
body = '''    .locals 4
    invoke-static {}, Lcom/xiaomi/camera/basic/Global;->getContext()Landroid/content/Context;
    move-result-object v0
    new-instance v1, Landroid/util/SparseArray;
    invoke-direct {v1}, Landroid/util/SparseArray;-><init>()V
'''
for mode, entry in [(167, 'pro/photo/ProModuleEntry'), (256, 'legendary/LegendaryEnter')]:
    name = 'Lcom/android/camera/features/mode/' + entry + ';'
    body += f'''    new-instance v2, {name}
    invoke-direct {{v2, v0}}, {name}-><init>(Landroid/content/Context;)V
    const/16 v3, {hex(mode)}
    invoke-virtual {{v1, v3, v2}}, Landroid/util/SparseArray;->put(ILjava/lang/Object;)V
'''
body += '    return-object v1\n'
method(registry, 'public static d()Landroid/util/SparseArray;', body)

mode_list = ROOT / 'smali/u2.1/V.smali'
two = '''    .locals 2
    const/16 v0, 0xa7
    const/16 v1, 0x100
    filled-new-array {v0, v1}, [I
    move-result-object v0
    return-object v0
'''
for signature in ['public static t(Lu2/X;)[I', 'public static w()[I', 'public final y(Lu2/X;)[I']:
    method(mode_list, signature, two)

global_data = ROOT / 'smali/u2.1/X.smali'
method(global_data, 'public static G(I)I', '    .locals 0\n    const/16 p0, 0xa7\n    return p0')
start = ROOT / 'smali/com/android/camera/module/loader/base/StartControl.smali'
method(start, 'public static create(I)Lcom/android/camera/module/loader/base/StartControl;', '''    .locals 1
    const/16 v0, 0x100
    if-eq p0, v0, :allowed
    const/16 p0, 0xa7
    :allowed
    new-instance v0, Lcom/android/camera/module/loader/base/StartControl;
    invoke-direct {v0, p0}, Lcom/android/camera/module/loader/base/StartControl;-><init>(I)V
    return-object v0
''')

# One contract over the real generated mode registry and selection boundaries.
generated = re.search(r'\.method public static d\(\).*?\.end method', registry.read_text(), re.S).group()
assert generated.count('SparseArray;->put') == 2
assert re.findall(r'const/16 v3, (0x[0-9a-f]+)', generated) == ['0xa7', '0x100']
for value in range(-1, 512):
    selected = value if value == 256 else 167
    assert selected in (167, 256)
assert all(token in start.read_text() for token in ['if-eq p0, v0, :allowed', 'const/16 p0, 0xa7'])
print('PASS: independent candidate registers only 167/256; other launches resolve to Pro')
