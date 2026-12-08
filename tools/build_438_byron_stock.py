"""Build the 17 Max stock-camera palette candidate from Build 467."""

import argparse
from io import BytesIO
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_437_os4080 import replace_once
from build_438_local import ANDROID, BUILT, FIRMWARE_SIGNER, REPO, TOOLS, file_digest, run, update_manifest, verify_apk
from build_438_m10r_color import ADAPTER as OLD_ADAPTER, BAKSMALI, BUILD as BASE_BUILD, OUTPUT as BASE, PACKAGE_PATH, SMALI_TOOLS
from build_438_photo_identity_fix import sign_adapter, verified_base, write_module_update

BUILD = 468
ADAPTER = f'Leica-camera-0.438-build{BUILD}.apk'
OUTPUT = REPO / f'dist/Leica-camera-0.438-build{BUILD}-17Max-Stock-Palette-KernelSU.zip'
SOURCE = REPO / 'work/release438-source'
OWNER = b'Lcom/kobbin/leicaflavor/ByronStockCamera;'
APK = b'a4177bd7bbb2bf57730d6911838fb8332ee5bec6d042e8671a6202378285eded'
CORE = b'f42dad31b5293e15ac1a804d5f457ffe1070c67bc612275c01df35731d2df8f3'


def verify_stock(base, stock_apk, odm):
    verify_apk(stock_apk, 'com.android.camera', 670005000, FIRMWARE_SIGNER)
    if file_digest(stock_apk).encode() != APK or file_digest(odm / 'lib64/hw/camera.qcom.core.so').encode() != CORE:
        raise ValueError('The stock camera or ODM core is from a different firmware')
    with ZipFile(stock_apk) as stock, ZipFile(BytesIO(base.read('original-camera.apk'))) as reference:
        names = {name for name in stock.namelist() if re.fullmatch(r'classes\d*\.dex', name)}
        if names != {name for name in reference.namelist() if re.fullmatch(r'classes\d*\.dex', name)}:
            raise ValueError('The stock camera no longer has the reference DEX set')
        for name in names:
            if stock.read(name) != reference.read(name):
                raise ValueError(f'The stock camera code differs in {name}')


def patch_dex(original, work):
    classes = work / 'classes'
    classes.mkdir()
    classpath = os.pathsep.join(map(str, (ANDROID, BUILT / 'classes', BUILT / 'modern-api.jar')))
    sources = []
    for name in ('ByronStockCamera', 'PaletteFilterHooks', 'PalettePrototypeHooks'):
        source = work / f'{name}.java'
        source.write_bytes((SOURCE / 'app-src' / source.name).read_bytes().replace(
            b'de.robv.android.xposed.', b'com.kobbin.leicaflavor.compat.'))
        sources.append(source)
    run('javac', '--release', '17', '-encoding', 'UTF-8', '-cp', classpath, '-d', classes, *sources)
    dex = work / 'new-dex'
    dex.mkdir()
    run('java', '-cp', TOOLS / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', '29', '--lib', ANDROID,
        '--classpath', classes, '--classpath', BUILT / 'classes', '--classpath', BUILT / 'modern-api.jar',
        '--output', dex, classes / PACKAGE_PATH / 'ByronStockCamera.class')

    additions, baseline = work / 'additions', work / 'baseline'
    run(*BAKSMALI, '-o', additions, dex / 'classes.dex')
    run(*BAKSMALI, '-o', baseline, original)
    package = baseline / PACKAGE_PATH
    (package / 'ByronStockCamera.smali').write_bytes((additions / PACKAGE_PATH / 'ByronStockCamera.smali').read_bytes())

    load = package / 'LeicaFlavor.smali'
    entry = load.read_bytes().replace(b'\r\n', b'\n')
    editor = (b'    invoke-static {v1}, Lcom/kobbin/leicaflavor/LeicaFlavor;'
              b'->installGalleryMomentEntry(Lcom/kobbin/leicaflavor/compat/callbacks/XC_LoadPackage$LoadPackageParam;)V\n')
    skip_editor = (b'    invoke-static {}, ' + OWNER + b'->isDevice()Z\n\n'
                   b'    move-result v2\n\n    if-eqz v2, :continue_stock_editor_check\n\n'
                   b'    return-void\n\n    :continue_stock_editor_check\n')
    entry = replace_once(entry, editor, skip_editor + editor)
    camera = b'    move-result-object v6\n\n    .line 147\n'
    install = (b'    iget-object v2, v1, Lcom/kobbin/leicaflavor/compat/callbacks/XC_LoadPackage$LoadPackageParam;'
               b'->classLoader:Ljava/lang/ClassLoader;\n\n'
               b'    invoke-static {v6, v2}, ' + OWNER + b'->install(Ljava/lang/String;Ljava/lang/ClassLoader;)Z\n\n'
               b'    move-result v2\n\n    if-eqz v2, :continue_stock_camera_check\n\n'
               b'    return-void\n\n    :continue_stock_camera_check\n')
    entry = replace_once(entry, camera, b'    move-result-object v6\n\n' + install + b'    .line 147\n')
    load.write_bytes(entry)
    startup = package / 'CameraStartup.smali'
    native = (b'    invoke-direct {p0}, Lcom/kobbin/leicaflavor/CameraStartup;->openNativeNezhaCamera()Z\n')
    launch = (b'    invoke-static {p0}, ' + OWNER + b'->open(Landroid/app/Activity;)Z\n\n'
              b'    move-result p1\n\n    if-eqz p1, :continue_native_camera_launch\n\n'
              b'    return-void\n\n    :continue_native_camera_launch\n')
    startup.write_bytes(replace_once(startup.read_bytes().replace(b'\r\n', b'\n'), native, launch + native))

    new = work / 'classes.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', new, baseline)
    return new.read_bytes()


def package(base, work, stock_apk, odm):
    original, key = verified_base(base, OLD_ADAPTER, work, BASE_BUILD)
    verify_stock(base, stock_apk, odm)
    with ZipFile(original) as adapter:
        manifest = update_manifest(adapter.read('AndroidManifest.xml'), version_name='0.438', build=BUILD,
                                   previous_version='0.438', previous_build=BASE_BUILD)
    changes = {name: (SOURCE / 'module-source' / name).read_bytes().replace(b'\r\n', b'\n')
               for name in ('platform.sh', 'customize.sh', 'service.sh', 'action.sh', 'uninstall.sh')}
    changes['customize.sh'] = changes['customize.sh'].replace(OLD_ADAPTER.encode(), ADAPTER.encode())
    changes['module.prop'] = replace_once(base.read('module.prop'), f'versionCode={BASE_BUILD}\n'.encode(),
                                         f'versionCode={BUILD}\n'.encode())
    changes['README.md'] = base.read('README.md') + (
        '\nBuild 468 增加小米 17 Max 国行 OS4.0.5.0.XAFCNXM 调色盘测试入口。'
        '使用本机原厂相机及相机底层。徕卡一瞬和二瞬待适配。\n'
    ).encode()
    changes[ADAPTER] = sign_adapter(original, work, BUILD, {'classes.dex': patch_dex(original, work),
                                                          'AndroidManifest.xml': manifest})
    write_module_update(base, work, key, changes, OLD_ADAPTER, ADAPTER, OUTPUT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock-apk', required=True, type=Path)
    parser.add_argument('--odm', required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='byron-stock-', dir=OUTPUT.parent) as temp, ZipFile(BASE) as base:
        package(base, Path(temp), args.stock_apk, args.odm)
    print(OUTPUT)
