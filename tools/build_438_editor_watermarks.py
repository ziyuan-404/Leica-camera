"""Rebuild the signed Build 468 adapter with the Gallery watermark catalogue fix."""

from io import BytesIO
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_437_os4080 import replace_once
from build_438_byron_stock import ADAPTER as OLD_ADAPTER, BUILD as BASE_BUILD, OUTPUT as BASE, SOURCE
from build_438_local import ANDROID, BUILT, REPO, TOOLS, run, update_manifest
from build_438_menu_fix import BAKSMALI, SMALI_TOOLS
from build_438_photo_identity_fix import PACKAGE_PATH, sign_adapter, verified_base, write_module_update

BUILD = 470
ADAPTER = f'Leica-camera-0.438-build{BUILD}.apk'
OUTPUT = REPO / f'dist/Leica-camera-0.438-build{BUILD}-Editor-Watermarks-KernelSU.zip'
IDS = (111, 88, 89, 90, 92, 91)


def verify_assets(base):
    with ZipFile(BytesIO(base.read('original-camera.apk'))) as camera, ZipFile(
            BytesIO(base.read('original-editor.apk'))) as editor:
        for id in IDS:
            path = f'assets/watermarks/leica/{id}/'
            members = {name for name in editor.namelist() if name.startswith(path) and not name.endswith('/')}
            expected = {name for name in camera.namelist() if name.startswith(path) and not name.endswith('/')}
            definitions = {path + name for name in ('config.json', 'meta.json', 'i18n.json')}
            if members != expected or not definitions <= members:
                raise ValueError(f'Incomplete bundled watermark {id}')
            camera_config, editor_config = (json.loads(apk.read(path + 'config.json')) for apk in (camera, editor))
            if (camera_config['metadata'] != editor_config['metadata']
                    or editor_config['metadata']['id'] != str(id)
                    or not editor_config.get('layout_group')
                    or any(camera.read(name) != editor.read(name) for name in members - definitions)):
                raise ValueError(f'Camera and editor template identities differ for watermark {id}')


def patch_dex(original, work):
    classes = work / 'classes'
    classes.mkdir()
    classpath = os.pathsep.join(map(str, (ANDROID, BUILT / 'classes', BUILT / 'modern-api.jar')))
    source = SOURCE / 'app-src/EditorLeicaWatermarks.java'
    run('javac', '--release', '17', '-encoding', 'UTF-8', '-cp', classpath, '-d', classes, source)
    jar = work / 'watermarks.jar'
    run('jar', 'cf', jar, '-C', classes, '.')
    dex = work / 'dex'
    dex.mkdir()
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29', '--lib', ANDROID,
        '--classpath', BUILT / 'classes', '--classpath', BUILT / 'modern-api.jar', '--output', dex, jar)
    additions, baseline = work / 'additions', work / 'baseline'
    run(*BAKSMALI, '-o', additions, dex / 'classes.dex')
    run(*BAKSMALI, '-o', baseline, original)
    for path in (additions / PACKAGE_PATH).glob('EditorLeicaWatermarks*.smali'):
        (baseline / PACKAGE_PATH / path.name).write_bytes(path.read_bytes())

    entry = baseline / PACKAGE_PATH / 'LeicaFlavor.smali'
    invocation = rb'(    invoke-static \{[vp]\d+\}, )Lcom/kobbin/leicaflavor/EditorLeicaIdentity;->installCurrent\(Ljava/lang/ClassLoader;\)V\n'
    source = entry.read_bytes().replace(b'\r\n', b'\n')
    matches = list(re.finditer(invocation, source))
    if len(matches) != 1:
        raise ValueError('Expected one exact-editor watermark installation point')
    anchor = matches[0]
    install = (b'\n' + anchor[1] + b'Lcom/kobbin/leicaflavor/EditorLeicaWatermarks;'
               b'->install(Ljava/lang/ClassLoader;)V\n')
    entry.write_bytes(replace_once(source, anchor[0], anchor[0] + install))
    patched = work / 'classes.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', patched, baseline)
    return patched.read_bytes()


def package(base, work):
    original, key = verified_base(base, OLD_ADAPTER, work, BASE_BUILD)
    verify_assets(base)
    with ZipFile(original) as adapter:
        manifest = update_manifest(adapter.read('AndroidManifest.xml'), version_name='0.438', build=BUILD,
                                   previous_version='0.438', previous_build=BASE_BUILD)
    changes = {
        ADAPTER: sign_adapter(original, work, BUILD, {'classes.dex': patch_dex(original, work),
                                                      'AndroidManifest.xml': manifest}),
        'module.prop': replace_once(base.read('module.prop'), f'versionCode={BASE_BUILD}\n'.encode(),
                                    f'versionCode={BUILD}\n'.encode()),
        'customize.sh': base.read('customize.sh').replace(OLD_ADAPTER.encode(), ADAPTER.encode()),
    }
    write_module_update(base, work, key, changes, OLD_ADAPTER, ADAPTER, OUTPUT)


if __name__ == '__main__':
    with TemporaryDirectory(prefix='editor-watermarks-', dir=OUTPUT.parent) as temp, ZipFile(BASE) as base:
        package(base, Path(temp))
    print(OUTPUT)
