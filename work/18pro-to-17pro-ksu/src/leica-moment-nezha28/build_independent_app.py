"""Build/sign/check the independent candidate, without installing it."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT.parents[1]
SRC = ROOT / 'src/leica-camera-independent'
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/independent-app'
OLD = ROOT / 'evidence/leica-moment-nezha28/resume-20261008/lsposed'
JDK = Path('/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home')
BT = Path('/Users/kobbin/.local/android-sdk/build-tools/34.0.0')
ENV = dict(os.environ, JAVA_HOME=str(JDK), PATH=str(JDK / 'bin') + ':' + os.environ['PATH'])


def run(*args):
    result = subprocess.run(list(map(str, args)), env=ENV, capture_output=True, text=True)
    with (build / 'build.log').open('a') as log:
        log.write(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


version = max(int(p.name) for root in [OUT, OLD] for p in root.iterdir() if p.is_dir() and p.name.isdigit()) + 1
build = OUT / str(version)
build.mkdir()
status = {'versionCode': version, 'versionName': f'0.{version}', 'installed': False, 'status': 'building'}
(build / 'status.json').write_text(json.dumps(status, indent=2))
try:
    import re
    config = SRC / 'apktool.yml'
    text = re.sub(r'  versionCode: .*', f'  versionCode: {version}', config.read_text())
    text = re.sub(r'  versionName: .*', f'  versionName: 0.{version}', text)
    config.write_text(text)
    run('python3', Path(__file__).with_name('prepare_independent_app.py'), '--check')
    run('python3', Path(__file__).with_name('limit_independent_modes.py'))
    run('python3', Path(__file__).with_name('patch_independent_permissions.py'))
    unsigned = build / 'unsigned.apk'
    apk = build / f'leica-camera-0.{version}-build{version}.apk'
    run(JDK / 'bin/java', '-Xmx4g', '-jar', PROJECT / 'tools/apktool.jar', 'b', SRC, '-o', unsigned)
    run(BT / 'zipalign', '-f', '16384', unsigned, apk)
    run(BT / 'apksigner', 'sign', '--ks', '/Users/kobbin/.android/debug.keystore', '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--key-pass', 'pass:android', apk)
    run(BT / 'apksigner', 'verify', apk)
    run(BT / 'zipalign', '-c', '16384', apk)
    badging = run(BT / 'aapt', 'dump', 'badging', apk)
    (build / 'badging.txt').write_text(badging)
    assert f"name='com.kobbin.leicacamera' versionCode='{version}' versionName='0.{version}'" in badging
    assert "application-label:'Leica camera'" in badging
    launch = next(line for line in badging.splitlines() if line.startswith('launchable-activity:'))
    assert "label='Leica camera'" in launch and "icon=''" not in launch
    status.update(status='built; runtime unverified', apk=str(apk), sha256=hashlib.sha256(apk.read_bytes()).hexdigest())
    print(json.dumps(status, indent=2))
except Exception as error:
    status.update(status='failed', error=str(error))
    raise
finally:
    (build / 'status.json').write_text(json.dumps(status, indent=2))
