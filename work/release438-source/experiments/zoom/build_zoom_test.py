"""Add rear lens-button zoom tuning to the signed Build 463 palette module."""

import argparse
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

TASK = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK.parents[3] / 'tools'))

from build_437_os4080 import replace_once
from build_438_local import ANDROID, BUILT, TOOLS, run, update_manifest
from build_438_menu_fix import BAKSMALI, SMALI_TOOLS
from build_438_photo_identity_fix import PACKAGE_PATH, sign_adapter, verified_base, write_module_update


BASE_BUILD = 463
PACKAGES = TASK.parent / 'packages'
BASE = PACKAGES / f'Leica-camera-0.438-build{BASE_BUILD}-Palette-Test-KernelSU.zip'
PREVIOUS_ADAPTER = f'Leica-camera-0.438-build{BASE_BUILD}.apk'
ZOOM_CLASSES = ('RearZoomAnimation', 'PuddingZoomAnimation')


def patch_dex(original, work, build):
    classes = work / 'classes'
    classes.mkdir()
    classpath = os.pathsep.join(map(str, (ANDROID, BUILT / 'classes', BUILT / 'modern-api.jar')))
    sources = [TASK / f'{name}.java' for name in ZOOM_CLASSES]
    if build == 464:
        sources[0] = TASK / 'build464/RearZoomAnimation.java'
    run('javac', '--release', '17', '-encoding', 'UTF-8', '-cp', classpath, '-d', classes, *sources)
    jar = work / 'zoom.jar'
    run('jar', 'cf', jar, '-C', classes, '.')
    dex = work / 'dex'
    dex.mkdir()
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29', '--lib', ANDROID,
        '--classpath', BUILT / 'classes', '--classpath', BUILT / 'modern-api.jar', '--output', dex, jar)

    additions, original_smali = work / 'additions', work / 'baseline'
    run(*BAKSMALI, '-o', additions, dex / 'classes.dex')
    run(*BAKSMALI, '-o', original_smali, original)
    smali_package = original_smali / PACKAGE_PATH
    for name in ZOOM_CLASSES:
        for path in (additions / PACKAGE_PATH).glob(f'{name}*.smali'):
            (smali_package / path.name).write_bytes(path.read_bytes())

    entry = smali_package / 'LeicaFlavor.smali'
    # Build 463 reaches this branch only for the recognized 6.7 camera APK.
    anchor = b'    invoke-static {v0}, Lcom/kobbin/leicaflavor/UltraCameraCompatibility;->install(Ljava/lang/ClassLoader;)V\n'
    new_call = (
        b'\n    invoke-static {v0}, Lcom/kobbin/leicaflavor/RearZoomAnimation;'
        b'->install(Ljava/lang/ClassLoader;)V\n'
    )
    entry.write_bytes(replace_once(entry.read_bytes().replace(b'\r\n', b'\n'), anchor, anchor + new_call))
    patched = work / 'patched.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', patched, original_smali)
    return patched.read_bytes()


def main(build):
    adapter = f'Leica-camera-0.438-build{build}.apk'
    output = PACKAGES / f'Leica-camera-0.438-build{build}-Palette-Zoom-KernelSU.zip'
    with TemporaryDirectory(prefix='zoom-build-', dir=TASK) as td, ZipFile(BASE) as base:
        work = Path(td)
        original, key = verified_base(base, PREVIOUS_ADAPTER, work, BASE_BUILD)
        with ZipFile(original) as apk:
            manifest = update_manifest(apk.read('AndroidManifest.xml'), version_name='0.438', build=build,
                                       previous_build=BASE_BUILD, previous_version='0.438')
        signed = sign_adapter(original, work, build, {'classes.dex': patch_dex(original, work, build),
                                                      'AndroidManifest.xml': manifest})
        installer = base.read('customize.sh')
        if installer.count(PREVIOUS_ADAPTER.encode()) != 2:
            raise ValueError('Unexpected adapter references in the Build 463 installer')
        changes = {
            adapter: signed,
            'module.prop': replace_once(base.read('module.prop'), f'versionCode={BASE_BUILD}\n'.encode(),
                                        f'versionCode={build}\n'.encode()),
            'customize.sh': installer.replace(PREVIOUS_ADAPTER.encode(), adapter.encode()),
            'README.md': base.read('README.md') + (
                f'\nBuild {build} 基于 Build {BASE_BUILD}，在 6.7 相机的后摄实体倍率按钮接入变焦动画调校。\n'
            ).encode('utf-8'),
        }
        write_module_update(base, work, key, changes, PREVIOUS_ADAPTER, adapter, output)
    print(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=int, choices=(464, 465), default=465)
    main(parser.parse_args().build)
