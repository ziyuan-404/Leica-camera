#!/usr/bin/env python3
"""Stage an App-only signed trial delta; preserve every other runtime input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import zipfile

SRC = Path(__file__).resolve().parent
PROJECT = SRC.parents[3]
E = SRC.parents[1]/'evidence'
BASE = E/'leica-moment-nezha28/resume-20261010'
PROFILE_OVERLAY_ALLOWLIST = {
    f'profiles/{profile}/scripts/{script}'
    for profile in ('pandora-os4020', 'pudding', 'pudding-os4020', 'popsicle', 'popsicle-os4020')
    for script in ('awb-live.js', 'field.js')
} | {'profiles/popsicle-os4020/scripts/raw-cfa.js'}
PROFILE_OVERLAY_ALLOWLIST.add('README.md')
ENTRY_PREWARM_OVERLAY_ALLOWLIST = {'editor-install.sh', 'README.md'}
LIFECYCLE_HOLDER_OVERLAY_ALLOWLIST = {
    'service.sh', 'editor-install.sh', 'action.sh', 'README.md',
}
HOLDER_FORCESTOP_OVERLAY_ALLOWLIST = {'service.sh', 'README.md'}
BGGR_TRIAL_221_OVERLAY_ALLOWLIST = {
    'profiles/pandora-os4020/scripts/raw-cfa.js',
    'profiles/pudding-os4020/scripts/raw-cfa.js',
    'profiles/pudding-os4020/cfa-coverage.json',
    'profiles/popsicle-os4020/scripts/raw-cfa.js',
    'profiles/popsicle-os4020/cfa-coverage.json',
    'README.md',
}
M9_TELE_MODE32_225_OVERLAY_ALLOWLIST = {
    'profiles/pandora-os4020/scripts/native.js',
    'README.md',
}
PM_MAIN_CFA_226_OVERLAY_ALLOWLIST = {
    'README.md',
    'profiles/popsicle-os4020/scripts/raw-cfa.js',
    'profiles/popsicle-os4020/cfa-coverage.json',
}
OS4040_227_OVERLAY_ALLOWLIST = {
    'README.md', 'session.sh',
    'profiles/pandora-os4020/scripts/raw-cfa.js',
    'scripts/awb-live.js',
    'profiles/popsicle-os4020/scripts/raw-cfa.js',
    'profiles/popsicle-os4020/cfa-coverage.json',
} | {
    f'profiles/{profile}/scripts/awb-live.js'
    for profile in ('pandora', 'pudding', 'popsicle', 'pandora-os4020', 'pudding-os4020', 'popsicle-os4020')
} | {
    f'profiles/{profile}/{name}'
    for profile in ('pudding-os4040',)
    for name in (
        'cfa-coverage.json', 'core.sha256', 'payload-extra.tar',
        'stock-config.sha256', 'chi-override.so', 'stock-native.sha256', 'profile.json',
        *(f'scripts/{script}.js' for script in (
            'awb-loader', 'raw-cfa', 'awb-live', 'native', 'prime', 'awb-ready',
            'field', 'readonly', 'color-diagnostics', 'tele-awb', 'aec-loader')),
    )
}


def overlay_allowlist(prior, version):
    transitions = {
        (216, 217): PROFILE_OVERLAY_ALLOWLIST,
        (217, 218): ENTRY_PREWARM_OVERLAY_ALLOWLIST,
        (218, 219): LIFECYCLE_HOLDER_OVERLAY_ALLOWLIST,
        (219, 220): HOLDER_FORCESTOP_OVERLAY_ALLOWLIST,
        (220, 221): BGGR_TRIAL_221_OVERLAY_ALLOWLIST,
        (220, 222): BGGR_TRIAL_221_OVERLAY_ALLOWLIST,
        (220, 223): BGGR_TRIAL_221_OVERLAY_ALLOWLIST,
        (223, 225): M9_TELE_MODE32_225_OVERLAY_ALLOWLIST,
        (225, 226): PM_MAIN_CFA_226_OVERLAY_ALLOWLIST,
        (226, 227): OS4040_227_OVERLAY_ALLOWLIST,
    }
    try:
        return transitions[(prior, version)]
    except KeyError as error:
        raise AssertionError('No reviewed overlay allowlist for this release transition') from error


def validate_overlays(prior, version, names, provided):
    if version == 225 and prior != 223:
        raise AssertionError(f'225 requires the full 223 baseline, got {prior}')
    if version == 226 and prior != 225:
        raise AssertionError(f'226 requires the full 225 baseline, got {prior}')
    if version == 227 and prior != 226:
        raise AssertionError(f'227 requires the full 226 baseline, got {prior}')
    if (prior, version) in {(218, 219), (219, 220), (220, 221), (220, 222), (220, 223), (223, 225), (225, 226), (226, 227)} and not provided:
        raise AssertionError(f'{prior}->{version} requires its reviewed overlays')
    if not provided:
        return
    expected = overlay_allowlist(prior, version)
    if set(names) != expected:
        raise AssertionError(f'Unexpected {prior}->{version} overlays: {sorted(names)}')


def update_service_ready_version(data, version):
    updated, count = re.subn(
        rb'ready:\$target:0\.\d+',
        f'ready:$target:0.{version}'.encode(),
        data,
    )
    if count != 1:
        raise AssertionError(f'Expected one service ready version marker, found {count}')
    return updated


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b''):
            sha.update(block)
    return sha.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-version', type=int, required=True)
    parser.add_argument('--version', type=int, required=True)
    parser.add_argument('--overlay-root', type=Path,
                        help='Module-relative files to overlay, limited to the reviewed release-specific allowlist')
    args = parser.parse_args()
    prior, version = args.from_version, args.version
    assert version > prior
    report = json.loads((E/'leica-moment-nezha28/resume-20261008/lsposed/build-state.json').read_text())
    assert report['versionCode'] == version and report['versionName'] == f'0.{version}'
    assert digest(Path(report['apk'])) == report['sha256']
    assert report['label'] == report['launcherLabel'] == 'Leica camera'
    old, out = BASE/f'ksu{prior}/module', BASE/f'ksu{version}/module'
    evidence = PROJECT/'work/series-os4020-20261015'
    delta = evidence/f'candidate{version}-delta.tar'
    receipt = evidence/f'candidate{version}-delta.json'
    installer = evidence/f'install-stage{version}.sh'
    assert old.is_dir() and not out.parent.exists(), 'Never overwrite a frozen candidate'
    assert not any(p.exists() for p in (delta, receipt, installer))
    overlays = {}
    if args.overlay_root:
        assert args.overlay_root.is_dir()
        for source in sorted(p for p in args.overlay_root.rglob('*') if p.is_file()):
            name = source.relative_to(args.overlay_root).as_posix()
            overlays[name] = source
    validate_overlays(prior, version, overlays, args.overlay_root is not None)
    baseline = {str(p.relative_to(old)): digest(p) for p in old.rglob('*') if p.is_file()}
    old_apk = f'Leica-camera-0.{prior}-build{prior}.apk'
    apk = f'Leica-camera-0.{version}-build{version}.apk'
    assert old_apk in baseline
    out.mkdir(parents=True)
    for name in baseline:
        target = out/name
        target.parent.mkdir(parents=True, exist_ok=True)
        os.link(old/name, target)

    def write(name, data):
        path = out/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        path.write_bytes(data)

    (out/old_apk).unlink()
    write(apk, Path(report['apk']).read_bytes())
    write('module.prop', re.sub(rb'versionCode=\d+', f'versionCode={version}'.encode(),
          re.sub(rb'version=0\.\d+', f'version=0.{version}'.encode(), (old/'module.prop').read_bytes())))
    write('service.sh', re.sub(rb'ready:\$target:0\.\d+', f'ready:$target:0.{version}'.encode(), (old/'service.sh').read_bytes()))
    for name in ('customize.sh', 'README.md'):
        text = (old/name).read_text().replace(f'0.{prior}', f'0.{version}').replace(f'build{prior}', f'build{version}')
        write(name, text.encode())
    for name, source in overlays.items():
        write(name, source.read_bytes())
    if 'service.sh' in overlays:
        write('service.sh', update_service_ready_version((out/'service.sh').read_bytes(), version))
    write('controls.zip', b'')
    with zipfile.ZipFile(out/'controls.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(out.glob('*.sh')):
            archive.write(path, path.name)
    write('install.sha256', ''.join(digest(out/name)+'  '+name+'\n' for name in ('customize.sh', 'README.md')).encode())
    excluded = {'runtime.sha256', 'install.sha256', 'README.md', 'payload.tar', 'payload.sha256', '.guard-proof'}
    names = sorted(str(p.relative_to(out)) for p in out.rglob('*') if p.is_file() and p.name not in excluded)
    added = set(overlays) - set(baseline)
    assert len(names) == len((old/'runtime.sha256').read_text().splitlines()) + len(added)
    write('runtime.sha256', ''.join(digest(out/name)+'  '+name+'\n' for name in names).encode())
    proof = out.parent/'.guard-input'
    proof.write_bytes(b'LCIDX1\n'+(out/'runtime.sha256').read_bytes())
    (out/'.guard-proof').unlink()
    subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(PROJECT/'sh/.leica-signing/private.pem'), '-out', str(out/'.guard-proof'), str(proof)], check=True)
    subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(PROJECT/'sh/.leica-signing/public.der'), '-keyform', 'DER', '-signature', str(out/'.guard-proof'), str(proof)], check=True)
    proof.unlink()
    changed = sorted(name for name in names+['runtime.sha256', '.guard-proof', 'install.sha256', 'README.md']
                     if name not in baseline or digest(out/name) != baseline[name])
    allowed = {apk, 'module.prop', 'service.sh', 'customize.sh', 'README.md', 'controls.zip', 'install.sha256', 'runtime.sha256', '.guard-proof'} | set(overlays)
    assert set(changed) == allowed, changed
    preserved = {name: sha for name, sha in baseline.items() if name not in allowed and name != old_apk}
    for name, sha in baseline.items():
        assert digest(old/name) == sha, 'Frozen input changed: '+name
    for name, sha in preserved.items():
        assert digest(out/name) == sha, 'Unexpected runtime change: '+name
    with tarfile.open(delta, 'w') as archive:
        for name in changed:
            archive.add(out/name, arcname=name)
    profile_overlays = sorted(name for name in overlays if name.startswith('profiles/'))
    common_script_overlays = sorted(name for name in overlays if name.endswith('.sh') and not name.startswith('profiles/'))
    receipt.write_text(json.dumps(dict(fromVersion=prior, version=version,
        appOnly=not bool(overlays),
        changed=changed, remove=[old_apk], preservedSHA256=preserved,
        baselineRuntimeManifestSHA256=baseline['runtime.sha256'], runtimeFiles=len(names),
        overlayFiles=sorted(overlays),
        preservedExistingProfiles=not any(name in baseline for name in profile_overlays),
        addedProfileFiles=sorted(name for name in added if name.startswith('profiles/')),
        profileScriptsChanged=profile_overlays, commonScriptsChanged=common_script_overlays,
        preservedCommonScripts=not bool(common_script_overlays),
        imagePipelineScriptsUnchanged=not bool(profile_overlays),
        editorInitializationChanged='editor-install.sh' in overlays,
        editorProviderApkUnchanged='original-editor.apk' not in overlays,
        nativeCfaProviderUnchanged=not bool(profile_overlays),
        nativeDsoUnchanged=not any(name.endswith('.so') for name in overlays),
        smartAETrialIncluded=False,
        newDevicesTested=False, releaseReady=False), indent=2)+'\n')
    installer.write_text(f'''#!/system/bin/sh
set -eu
MODDIR=/data/adb/modules/leica_camera_nezha28
[ "$(sed -n 's/^versionCode=//p' "$MODDIR/module.prop")" = {prior} ]
[ "$(sha256sum "$MODDIR/runtime.sha256" | cut -d' ' -f1)" = {baseline['runtime.sha256']} ]
(cd "$MODDIR" && sha256sum -c runtime.sha256 >/dev/null)
. "$MODDIR/root-runtime.sh"
touch "$MODDIR/disable"
recover() {{
  result=$?
  if [ "$result" != 0 ]; then
    touch "$MODDIR/disable"
    setprop sys.leica_camera.guard blocked
    setprop sys.leica_camera.runtime pending
    setprop ctl.start vendor.camera-provider
    setprop ctl.start cameraserver
  fi
}}
trap recover EXIT
[ "$(getenforce)" = Enforcing ]
. "$MODDIR/camera-install.sh"
camera_quiesce_previous
setprop ctl.stop cameraserver
setprop ctl.stop vendor.camera-provider
"$ROOT_BUSYBOX" tar -xpf /data/local/tmp/leica-stage{version}-delta.tar -C "$MODDIR"
rm "$MODDIR/{old_apk}"
CLASSPATH="$MODDIR/{apk}" app_process /system/bin com.kobbin.leicaflavor.P --check "$MODDIR"
(cd "$MODDIR" && sha256sum -c runtime.sha256 >/dev/null)
. "$MODDIR/platform.sh"
camera_abi_supported
setprop ctl.start vendor.camera-provider
setprop ctl.start cameraserver
install_apk "$MODDIR/{apk}"
CLASSPATH="$MODDIR/{apk}" app_process /system/bin com.kobbin.leicaflavor.P --repair "$MODDIR"
rm "$MODDIR/disable"
echo STAGE{version}_READY_FOR_REBOOT
''')
    subprocess.run(['sh', '-n', str(installer)], check=True)
    slim_audit = old.parent/'slim-audit.json'
    if slim_audit.is_file():
        os.link(slim_audit, out.parent/'slim-audit.json')
    print(json.dumps(dict(version=version, apk=apk, runtimeFiles=len(names), changed=changed,
        overlayFiles=sorted(overlays), preservedFiles=len(preserved), signed=True, releaseReady=False)))


if __name__ == '__main__':
    main()
