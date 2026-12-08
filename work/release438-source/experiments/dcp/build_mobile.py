"""Build two KernelSU imaging trials from the locally signed build 470."""

import base64
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

from compare import LAB, WORKTREE, embedded_profile, use_checkout


SOURCE = Path(__file__).resolve().parent
PORT = WORKTREE.parent / 'm17-camera-port'
BASE = PORT / 'dist/Leica-camera-0.438-build470-Editor-Watermarks-KernelSU.zip'
ADAPTER = 'Leica-camera-0.438-build470.apk'
PROFILE = 'profiles/popsicle-os4080/scripts/native.js'
TARGET = WORKTREE.parent / 'Adobe DCP'
LENSES = {
    '2': (6.62, 'Wide', 'LCExifProbe_B.dng'),
    '3': (2.57, 'Ultrawide', 'LCExifProbe_ultrawide.dng'),
    '4': (21.77, 'Telephoto', 'LCExifProbe_telephoto.dng'),
}
OUTPUT = WORKTREE / 'dist'
ILLUMINANTS = (4000, 4500, 5000, 5500, 6000, 6500)
START = b'const result=await rpc.exports.load();if(M10R_NATIVE_ENABLE)'
EVENT_FILTER = b"LeicaColorDiag:I LeicaGalleryEntry:I '*:S'"


def cube():
    samples = np.linspace(0, 1, 17, dtype=np.float32)
    return np.stack(np.meshgrid(samples, samples, samples, indexing='ij'), axis=-1).reshape(17, 289, 3)


def encode(lut, cct):
    if lut.shape != (17, 289, 3) or not np.isfinite(lut).all():
        raise ValueError(f'Bad LUT at {cct} K')
    if np.max(np.abs(lut[0, 0])) > 0.02 or np.min(lut[-1, -1]) < 0.4:
        raise ValueError(f'Bad black/white endpoints at {cct} K')
    data = np.round(np.clip(lut, 0, 1) * 65535).astype('<u2').tobytes()
    return {'cct': cct, 'data': base64.b64encode(data).decode('ascii')}


def phone_tables():
    use_checkout('OffLineM9')
    use_checkout('AnyCam')
    from m9 import dcp as offline_dcp
    from anycam.engines import m9
    from anycam.engines.m9_awb import Awb

    look = m9.decode_m9_bin()
    awb = Awb()
    pixels = cube()
    tables = {'A': {}, 'B': {}}
    for physical, (focal, lens, filename) in LENSES.items():
        calibration = LAB / 'inputs' / filename
        source = embedded_profile(calibration)
        tags, tag_codes = offline_dcp.read_dng_tags(str(calibration))
        value = tags.get('FocalLength')
        measured = value[0] / value[1] if isinstance(value, tuple) else value
        if measured is None or abs(float(measured) - focal) > 0.06:
            raise ValueError(f'Expected the 17 Pro Max {lens} camera at {focal} mm in {filename}')
        source_offline = offline_dcp.DCPProfile.from_tags(tag_codes, name=f'17 Pro Max {lens} DNG matrices')
        target = offline_dcp.load_dcp(str(TARGET / f'Xiaomi 17 Ultra Rear {lens} Camera Adobe Standard.dcp'))
        # AISP outputs white-balanced linear RGB. Remove the lens's D50 gain before AnyCam's scene WB.
        unbalanced = np.ascontiguousarray(pixels * source_offline.n50(), dtype=np.float32)
        dcp_rows, anycam_rows = [], []
        for cct in ILLUMINANTS:
            dcp_rows.append(encode(offline_dcp.convert_camera(pixels, source_offline, target, cct), cct))
            neutral, _ = source.neutral_of_white(offline_dcp.cct_to_xyz(cct))
            wb = m9.solve_wb(unbalanced, source, neutral, 2 ** 0.5, 1500, 'camera', look, awb,
                             use_hsm=False, device='cpu')
            anycam_rows.append(encode(m9.render(unbalanced, source, look, wb, 2 ** 0.5,
                                                  use_hsm=False, device='cpu'), cct))
        tables['A'][physical] = {'focal': focal, 'name': lens, 'rows': dcp_rows}
        tables['B'][physical] = {'focal': focal, 'name': lens, 'rows': anycam_rows}
    return tables


def one_replace(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Expected exactly one build 470 anchor: {before!r}')
    return source.replace(before, after)


def share_entry_checks(original, variant):
    if variant == 'A':
        anchor = b'hooks.push(h);requestInstalled.add(m.name);'
        original = one_replace(original, anchor, anchor + b'\n'
                               b'      if(m.name==="com.xiaomi.plugin.mialgoallinone.so")'
                               b'recordMobileDcpEntry(entry,spec.requestHead||requestHead);')
        anchor = b'            requestDestroy(this.shadow);counts.requestReturned++;'
        return one_replace(original, anchor,
                           b'            if(m.name==="com.xiaomi.plugin.mialgoallinone.so")'
                           b'mobileDcpAllinOneResult?.(this.shadow,ret.toInt32());\n' + anchor)
    anchor = b'    }));\n  }\n  rpc.exports={\n    load(mode=\'private\')'
    original = one_replace(original, anchor, b'    }));\n'
                           b'    if(label==="DIPS-Run"||label==="legendST-process-v1")recordMobileDcpEntry(address,bytes);\n'
                           b'  }\n  rpc.exports={\n    load(mode=\'private\')')
    anchor = b'onEnter(args){\n          this.detail={id:++sequence,thread:Process.getCurrentThreadId(),object:args[0].toString(),request:args[1].toString()};'
    original = one_replace(original, anchor, anchor + b'\n'
                           b'          this.dcpTrialFrame=mobileDcpB2y?.prepare(args);')
    anchor = b"onLeave(ret){send({event:'gainmap-b2y-request-return',"
    return one_replace(original, anchor, b'onLeave(ret){mobileDcpB2y?.complete(this.dcpTrialFrame,ret.toInt32());'
                       b"send({event:'gainmap-b2y-request-return',")


def patched_script(original, variant, lenses):
    config = json.dumps({'variant': variant, 'lenses': lenses}, separators=(',', ':')).encode()
    kernel = json.dumps((SOURCE / 'mobile.c').read_text(encoding='utf-8')).encode()
    wrapper = (SOURCE / 'mobile.js').read_bytes().replace(b'\r\n', b'\n')
    patched = wrapper + b'\n' + share_entry_checks(original, variant)
    start = (b'const result=await rpc.exports.load();'
             b'send({event:"dcp-trial-start",variant:' + json.dumps(variant).encode() + b',pid:Process.id});'
             b'try { installMobileDcpTrial(' + config + b',' + kernel + b'); } '
             b'catch(e) { logMobileDcpTrial(' + json.dumps(variant).encode() +
             b',"setup-skipped",{reason:String(e)}); } '
             b'if(M10R_NATIVE_ENABLE)')
    return one_replace(patched, START, start)


def trial_adapter(original, work):
    from build_438_local import run
    from build_438_photo_identity_fix import BAKSMALI, PACKAGE_PATH, SMALI_TOOLS, sign_adapter

    dex = work / 'classes.dex'
    with ZipFile(original) as apk:
        dex.write_bytes(apk.read('classes.dex'))
    smali = work / 'adapter-smali'
    run(*BAKSMALI, '-o', smali, dex)
    entry = smali / PACKAGE_PATH / 'LeicaFlavor.smali'
    source = entry.read_text(encoding='utf-8')
    for symbol, count in (('M9NeutralPostprocess;->install', 2),
                          ('M10REnhancementColor;->installCurrent', 1)):
        target = re.escape(f'L{PACKAGE_PATH.as_posix()}/{symbol}')
        source, removed = re.subn(
            rf'^[ \t]+invoke-static(?:/range)? \{{[^\n]*\}}, {target}\([^\n]*\)V\n',
            '', source, flags=re.MULTILINE,
        )
        if removed != count:
            raise ValueError(f'Expected {count} build 470 adapter calls to {symbol}, found {removed}')
    entry.write_text(source, encoding='utf-8')
    patched = work / 'trial-classes.dex'
    run('java', '-cp', SMALI_TOOLS, 'org.jf.smali.Main', 'assemble', '-a', '34', '-o', patched, smali)
    return sign_adapter(original, work, 470, {'classes.dex': patched.read_bytes()})


def main():
    sys.path.insert(0, str(PORT / 'tools'))
    from build_438_photo_identity_fix import verified_base, write_module_update

    tables = phone_tables()
    OUTPUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix='dcp-mobile-', dir=LAB) as tmp, ZipFile(BASE) as base:
        work = Path(tmp)
        original, key = verified_base(base, ADAPTER, work, 470)
        adapter = trial_adapter(original, work)
        diagnostics = base.read('diagnostics.sh')
        if diagnostics.count(EVENT_FILTER) != 3:
            raise ValueError('Unexpected build 470 camera event filters')
        diagnostics = diagnostics.replace(EVENT_FILTER, b'LeicaDcpTrial:I ' + EVENT_FILTER)
        for variant, build, label in (('A', 481, 'DCP-Linear-M9'), ('B', 482, 'AnyCam-M9')):
            runtime = patched_script(base.read(PROFILE), variant, tables[variant])
            script = work / f'{label}.js'
            script.write_bytes(runtime)
            subprocess.run(['node', '--check', str(script)], check=True)
            prop = one_replace(base.read('module.prop'), b'versionCode=470\n', f'versionCode={build}\n'.encode())
            prop = one_replace(prop, b'name=Leica camera\n', f'name=Leica camera {label} Test\n'.encode())
            installer = one_replace(base.read('customize.sh'), b'. "$MODPATH/root-runtime.sh"\n',
                                    b'. "$MODPATH/root-runtime.sh"\n'
                                    b'[ "$(getprop ro.product.device)" = popsicle ] && '
                                    b'[ "$(getprop ro.build.version.incremental)" = OS4.0.8.0.XPBCNXM ] || '
                                    b'abort "This test requires Xiaomi 17 Pro Max OS4.0.8.0.XPBCNXM"\n')
            profile_print = 'ui_print "- 已验证的相机底层配置：$CAMERA_PROFILE"\n'.encode()
            installer = one_replace(installer, profile_print,
                                    b'[ "$CAMERA_PROFILE" = popsicle-os4080 ] || abort "Expected popsicle-os4080"\n' + profile_print)
            preload_perm = b'set_perm "$MODPATH/camera-preload.conf" 0 0 0600'
            installer = one_replace(installer, preload_perm, preload_perm + b'\n'
                                    b'if camera_current_ready; then\n'
                                    b'  mv "$MODPATH/camera-preload.conf" "$MODPATH/camera-preload.conf.suspended" '
                                    b'|| abort "Could not suspend redundant pre-boot camera mount"\n'
                                    b'fi')
            path = OUTPUT / f'Leica-camera-0.438-build{build}-{label}-KernelSU.zip'
            changes = {PROFILE: runtime, ADAPTER: adapter, 'module.prop': prop, 'customize.sh': installer,
                       'diagnostics.sh': diagnostics}
            write_module_update(base, work, key, changes, ADAPTER, ADAPTER, path)
            print(path, flush=True)


if __name__ == '__main__':
    main()
