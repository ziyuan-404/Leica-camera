"""Package the M10R editor export correction on the signed Build 466 base."""

import os
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile

from build_437_os4080 import replace_once
from build_438_local import ANDROID, BUILT, REPO, TOOLS, run, update_manifest
from build_438_menu_fix import BAKSMALI, SMALI_TOOLS
from build_438_photo_identity_fix import PACKAGE_PATH, sign_adapter, verified_base, write_module_update


BUILD = 467
BASE_BUILD = 466
BASE = REPO / 'work/release438-source/experiments/packages' / f'Leica-camera-0.438-build{BASE_BUILD}-Palette-Preview-KernelSU.zip'
SOURCE = REPO / 'work/release438-source/app-src'
OUTPUT = REPO / f'dist/Leica-camera-0.438-build{BUILD}-M10R-Color-KernelSU.zip'
OLD_ADAPTER = f'Leica-camera-0.438-build{BASE_BUILD}.apk'
ADAPTER = f'Leica-camera-0.438-build{BUILD}.apk'
COLOR_CLASSES = ('M10RColorMatch', 'M10REnhancementColor')


def patch_dex(original, work):
    classes = work / 'classes'
    classes.mkdir()
    classpath = os.pathsep.join(map(str, (ANDROID, BUILT / 'classes', BUILT / 'modern-api.jar')))
    sources = [SOURCE / f'{name}.java' for name in COLOR_CLASSES]
    run('javac', '--release', '17', '-encoding', 'UTF-8', '-cp', classpath, '-d', classes, *sources)
    jar = work / 'm10r-color.jar'
    run('jar', 'cf', jar, '-C', classes, '.')
    dex = work / 'dex'
    dex.mkdir()
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29', '--lib', ANDROID,
        '--classpath', BUILT / 'classes', '--classpath', BUILT / 'modern-api.jar', '--output', dex, jar)

    additions, baseline = work / 'additions', work / 'baseline'
    run(*BAKSMALI, '-o', additions, dex / 'classes.dex')
    run(*BAKSMALI, '-o', baseline, original)
    for name in COLOR_CLASSES:
        for path in (additions / PACKAGE_PATH).glob(f'{name}*.smali'):
            (baseline / PACKAGE_PATH / path.name).write_bytes(path.read_bytes())

    # This entry is reached only by the exact current editor in its main process.
    entry = baseline / PACKAGE_PATH / 'LeicaFlavor.smali'
    anchor = (b'    invoke-static {v0}, Lcom/kobbin/leicaflavor/M10REditorLabel;'
              b'->installCurrent(Ljava/lang/ClassLoader;)V\n')
    install = (b'    invoke-static {v0}, Lcom/kobbin/leicaflavor/M10REnhancementColor;'
               b'->installCurrent(Ljava/lang/ClassLoader;)V\n\n')
    entry.write_bytes(replace_once(entry.read_bytes().replace(b'\r\n', b'\n'), anchor, install + anchor))
    patched = work / 'classes.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', patched, baseline)
    return patched.read_bytes()


def package(base, work):
    original, key = verified_base(base, OLD_ADAPTER, work, BASE_BUILD)
    with ZipFile(original) as apk:
        manifest = update_manifest(apk.read('AndroidManifest.xml'), version_name='0.438', build=BUILD,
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
    with TemporaryDirectory(prefix='m10r-color-', dir=OUTPUT.parent) as directory, ZipFile(BASE) as base:
        package(base, Path(directory))
    print(OUTPUT)
