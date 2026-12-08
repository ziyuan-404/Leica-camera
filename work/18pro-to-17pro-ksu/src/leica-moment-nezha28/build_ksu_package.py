#!/usr/bin/env python3
"""Build the slim delivery by omitting byte-identical system camera resources."""
import re
import io
import hashlib
import json
from pathlib import Path
import shutil
import os
import subprocess
import sys
import tarfile
import zipfile
from prepare_no_gpu_diagnostic import without_gpu_diagnostic
from build_series_profiles import attach as attach_series_profiles
from prepare_m9_tmc_pair import prepare as prepare_m9_tmc_pair
from prepare_awb_startup import prepare as prepare_awb_startup
from prepare_3a_isolation import transform_awb, transform_field
from prepare_m3_tele_scene22 import prepare as prepare_m3_tele_scene22

root = Path(__file__).resolve().parents[2]
source = Path(__file__).resolve().parent
subprocess.run(['python3', str(source / 'check_camera_startup.py')], check=True)
subprocess.run(['python3', str(source / 'check_camera_preload_cache.py')], check=True)
subprocess.run(['python3', str(source / 'check_ota_raw_profile.py')], check=True)
subprocess.run(['python3', str(source / 'check_series_cfa.py')], check=True)
subprocess.run(['python3', str(source / 'check_awb_startup.py')], check=True)
subprocess.run(['python3', str(source / 'check_3a_isolation.py')], check=True)
subprocess.run(['python3', str(source / 'check_m3_tele_scene22.py')], check=True)
subprocess.run(['python3', str(source / 'check_uninstall.py')], check=True)
base = root / 'evidence/leica-moment-nezha28/resume-20261010'
previous = base / 'ksu110/module'
report = json.loads((root / 'evidence/leica-moment-nezha28/resume-20261008/lsposed/build-state.json').read_text())
version = report['versionCode']
assert version > 110
out = base / f'ksu{version}/module'
assert not out.exists(), 'Do not overwrite a frozen build'
out.mkdir(parents=True)
excluded = {'module.prop', 'README.md', 'customize.sh', 'runtime.sha256', 'install.sha256', 'payload.tar', 'payload.sha256'}
for item in previous.rglob('*'):
    if not item.is_file() or item.name in excluded or item.name.startswith('Leica-camera-'):
        continue
    target = out / item.relative_to(previous)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(item, target)
for name, target in [('ksu_service.sh', 'service.sh'), ('ksu_session.sh', 'session.sh'),
                     ('ksu_customize.sh', 'customize.sh'), ('ksu_uninstall.sh', 'uninstall.sh'),
                     ('ksu_platform.sh', 'platform.sh'), ('ksu_action.sh', 'action.sh'), ('ksu_diagnostics.sh', 'diagnostics.sh'), ('KSU_README.md', 'README.md')]:
    shutil.copyfile(source / name, out / target)
for name, target in [('ksu_camera_install.sh', 'camera-install.sh'), ('ksu_post_fs_data.sh', 'post-fs-data.sh'), ('ksu_root_runtime.sh', 'root-runtime.sh')]:
    shutil.copyfile(source / name, out / target)
shutil.copyfile(source / 'ksu_editor_install.sh', out / 'editor-install.sh')
editor_source = root / 'evidence/gallery-v2-research/second-moment-20261012/target-mediaeditor.apk'
assert hashlib.sha256(editor_source.read_bytes()).hexdigest() == '92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07'
try:
    os.link(editor_source, out / 'original-editor.apk')
except OSError:
    shutil.copyfile(editor_source, out / 'original-editor.apk')
shutil.copyfile(source / 'color_diagnostics.js', out / 'scripts/color-diagnostics.js')
awb = out / 'scripts/awb-live.js'
original = next(row for row in json.loads((out / 'source-scripts.json').read_text()) if row['name'] == 'awb-live')
prefix_bytes = Path(original['source']).read_bytes()
assert awb.read_bytes().startswith(prefix_bytes)
awb.write_bytes(prefix_bytes + b'''
(async()=>{try{
  let ready=false;
  for(let i=0;i<1200;i++){
    const targets=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/camera/components/com.xiaomi.stats.awb.so');
    const query=targets.length===1?targets[0].base.add(0x18080).readPointer():ptr(0);
    const owner=query.isNull()?null:Process.findModuleByAddress(query);
    if(owner&&owner.path==='/odm/lib64/hw/camera.qcom.core.so'){ready=true;break;}
    await new Promise(resolve=>setTimeout(resolve,250));
  }
  if(!ready)throw Error('Original CHI interface not ready after 300s; open Camera and complete first-use guide');
  const result=await rpc.exports.load();
  await rpc.exports.selectmode(1);
  send({event:'__leica_ready__',result});
}catch(error){send({event:'__leica_failed__',error:String(error),stack:error.stack});}})();
''')
# Preserve the exact S1 runtime verified on the phone, including pool resolution.
field_source = source / 'field.js.s1cand'
assert hashlib.sha256(field_source.read_bytes()).hexdigest() == 'ca0aa4427aab0890b55262340d46143974b499697bca5d6d86940e3eee6a4507'
(out / 'scripts/field.js').write_bytes(field_source.read_bytes())
shutil.copyfile(source / 'ksu_awb_ready.js', out / 'scripts/awb-ready.js')
subprocess.run(['python3', str(source / 'check_raw_cfa_layout.py')], check=True)
(out / 'scripts/raw-cfa.js').write_text((source / 'raw_cfa_layout.js').read_text() + '''
try { send({event:'__leica_ready__',result:rpc.exports.load()}); }
catch(error) { send({event:'__leica_failed__',error:String(error),stack:error.stack}); }
''')
sources_path = out / 'source-scripts.json'
sources = json.loads(sources_path.read_text())
native = out / 'scripts/native.js'
# The old read-only configure/upload observers stalled GPU rebuilds on device.
# Remove only that diagnostic block; preserve the original dynamic color path.
prepare_m9_tmc_pair()
native_source = root / 'evidence/leica-moment-nezha28/tone-20261012/native.js'
assert hashlib.sha256(native_source.read_bytes()).hexdigest() == '8ed4056843257a806ceb7118afac8275b0208bacc04d27989a8b0cfcd4905718'
native.write_text(prepare_m3_tele_scene22(native_source.read_text())[0])
native_row = next(row for row in sources if row['name'] == 'native')
native_row.update(source=str(native_source), sha256=hashlib.sha256(native_source.read_bytes()).hexdigest(), removedDiagnostics=['preview-config-v90'])
field_row = next(row for row in sources if row['name'] == 'field')
field_row.update(source=str(field_source), sha256=hashlib.sha256(field_source.read_bytes()).hexdigest())
sources_path.write_text(json.dumps(sources, indent=2) + '\n')
service = out / 'service.sh'
service.write_text(re.sub(r'ready:\$target:0\.\d+', f'ready:$target:0.{version}', service.read_text()))
readme = out / 'README.md'
readme.write_text(readme.read_text().replace('0.114', f'0.{version}').replace('build114', f'build{version}'))
installer = out / 'customize.sh'
installer.write_text(installer.read_text().replace('0.114', f'0.{version}').replace('build114.apk', f'build{version}.apk'))

shutil.copyfile(report['apk'], out / f'Leica-camera-0.{version}-build{version}.apk')
# Uninstall only this exact delivery's adapter, never a later user update.
p = out / 'uninstall.sh'
p.write_text(p.read_text().replace('cf7d8c5b04ae06457b9121860a32abbe00f398698fe9a7ac6a074dbe3cde6107', report['sha256']))
(out / 'module.prop').write_text(f'id=leica_camera_nezha28\nname=Leica camera\nversion=0.{version}\nversionCode={version}\nauthor=酷安kobbin\ndescription=小米 HyperOS 4+ 精简版；原厂 M3/M9；实况运镜已移除；底层不匹配时待适配；自动相机诊断日志位于Download。\n')


def digest(stream):
    sha = hashlib.sha256()
    for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
        sha.update(chunk)
    return sha.hexdigest()


# Nezha28 original harbo SR stack. The private libharbo is algo 2.1.6; this
# device's own harbo_sr_config.json is 2.1.2, which aborts AISP SR init and made
# every digitally zoomed (10x) Legend snapshot come out black. service.sh puts
# these into the config layer so libharbo finds a matching config and models.
harbo_source = base / 'harbo-nezha2/odm/etc/camera'
harbo_out = out / 'harbo'
harbo_out.mkdir()
harbo_files = sorted(harbo_source.glob('harbo_sr_p1_*.minn')) + [
    harbo_source / 'harbo_o1_sr_tone.minn', harbo_source / 'harbo_sr_config.json']
assert len(harbo_files) == 18
for item in harbo_files:
    shutil.copyfile(item, harbo_out / item.name)
assert b'"version": "algo_v2.1.6__p1_20260123"' in (harbo_out / 'harbo_sr_config.json').read_bytes()


diff = json.loads((base / 'slim/config-diff.json').read_text())
stock = diff['stock']
prefix = 'data/vendor/camera/leica-moment-nezha28/isolated-config-v84/'
new_prefix = 'data/vendor/camera/leica-moment-nezha28/config-delta/'
skipped = []
kept = []
with tarfile.open(previous / 'payload.tar') as old, tarfile.open(out / 'payload.tar', 'w') as slim:
    for item in old:
        assert item.isfile() or item.isdir()
        if item.name == prefix.rstrip('/') or item.name.startswith(prefix):
            if item.isdir():
                continue
            name = item.name[len(prefix):]
            sha = digest(old.extractfile(item))
            if sha == stock.get(name):
                skipped.append({'name': name, 'bytes': item.size, 'sha256': sha})
                continue
            assert any(row['name'] == name and row['sha256'] == sha for row in diff['delta'])
            kept.append({'name': name, 'bytes': item.size, 'sha256': sha})
            stream = old.extractfile(item)
            item.name = new_prefix + name
        else:
            stream = old.extractfile(item) if item.isfile() else None
        if item.name == 'data/vendor/lcpref/pandora_sunny_stx9500u_wide_ii.bin':
            original = stream.read(); stream.close()
            assert hashlib.sha256(original).hexdigest() == '789c68f7e26f413bd1eee150507295432f56e72ec031ee3034f08ae92dca1543'
            calibrated = (root / 'evidence/leica-moment-nezha28/yellow-20261011/blue-texture-trial/main-preference.bin').read_bytes()
            assert hashlib.sha256(calibrated).hexdigest() == '8def847ceabb0adda4ff77aaadd3a6062758fe0fade3f302cbe3e624bd87d32b'
            assert len(calibrated) == item.size
            stream = io.BytesIO(calibrated)
        if item.name == 'data/vendor/lcaec/pandora_sunny_stx9500u_wide_ii.bin':
            original = stream.read(); stream.close()
            assert hashlib.sha256(original).hexdigest() == 'd88b5287fedebcc9aa95b6c161b3cc637d2cbc23b458f0264e13db0b4a103828'
            # Preserve the exact exposure configuration used in the accepted LTM trial.
            calibrated = (root / 'evidence/leica-moment-nezha28/yellow-20261011/aec-main-minus-two-thirds.bin').read_bytes()
            assert hashlib.sha256(calibrated).hexdigest() == '97e0cd141df8cf0180255dd20357a1f1e3f8c8e56a5b20327937ef38c0206913'
            assert len(calibrated) == item.size
            stream = io.BytesIO(calibrated)
        slim.addfile(item, stream)
        if stream:
            stream.close()
assert len(skipped) == 582 and len(kept) == 17
# Audit is local; distribution only needs the fingerprints and original scripts.
(out.parent / 'slim-audit.json').write_text(json.dumps({'skipped': skipped, 'delta': kept}, indent=2))
(out / 'stock-config.sha256').write_text(''.join(sha + '  ' + name + '\n' for name, sha in sorted(stock.items())))
(out / 'stock-native.sha256').write_text((base / 'slim/stock-native.sha256').read_text().replace('/data/local/tmp/leica-native-odm-view/', ''))
attach_series_profiles(out, tele_mode32=version >= 225)
# New devices need time to complete the original camera's first-use guide.
for profile in ('pudding', 'popsicle'):
    path = out / 'profiles' / profile / 'scripts/awb-live.js'
    text = path.read_text()
    assert text.count('for(let i=0;i<80;i++)') == 1
    text = text.replace('for(let i=0;i<80;i++)', 'for(let i=0;i<1200;i++)')
    text = text.replace('Original CHI interface not ready after warmup', 'Original CHI interface not ready after 300s; open Camera and complete first-use guide')
    path.write_text(text)
for path in [out / 'scripts/awb-live.js'] + list((out / 'profiles').glob('*/scripts/awb-live.js')):
    if not path.parent.parent.name.endswith('-os4020'):
        path.write_text(prepare_awb_startup(transform_awb(path.read_text())))
    subprocess.run(['node', str(source / 'check_ksu_awb_ready.js'), str(path)], check=True)
for path in [out / 'scripts/field.js'] + list((out / 'profiles').glob('*/scripts/field.js')):
    if not path.parent.parent.name.endswith('-os4020'):
        path.write_text(transform_field(path.read_text()))
    subprocess.run(['node', '--check', str(path)], check=True)
subprocess.run(['python3', str(source / 'build_ksu_loader.py')], check=True)
shutil.copyfile(root / 'runtime/frida-core-android/leica-loader', out / 'bin/leica-loader')
shutil.copyfile(root / 'runtime/frida-core-android/leica-socket-label.so', out / 'bin/leica-socket-label.so')



def manifest(name, files):
    rows = []
    for p in sorted(files):
        with p.open('rb') as stream:
            rows.append(digest(stream) + '  ' + str(p.relative_to(out)) + '\n')
    (out / name).write_text(''.join(rows))


with zipfile.ZipFile(out / 'controls.zip','w',compression=zipfile.ZIP_DEFLATED) as controls:
    for path in sorted(out.glob('*.sh')):
        controls.write(path,path.name)
manifest('install.sha256', [out / 'customize.sh', out / 'README.md'])
manifest('payload.sha256', [out / 'payload.tar'])
excluded = {'runtime.sha256', 'install.sha256', 'README.md', 'payload.tar', 'payload.sha256'}
manifest('runtime.sha256', [p for p in out.rglob('*') if p.is_file() and p.name not in excluded])
# Sign the expected state with the offline laptop key, never shipped in ZIP.
proof_input=out.parent/'.guard-input'
proof_input.write_bytes(b'LCIDX1\n'+(out/'runtime.sha256').read_bytes())
subprocess.run(['openssl','dgst','-sha256','-sign',str(root.parents[1]/'sh/.leica-signing/private.pem'),
                '-out',str(out/'.guard-proof'),str(proof_input)],check=True)
proof_input.unlink()
if '--stage-only' in sys.argv[1:]:
    print(out, flush=True)
    sys.exit(0)
archive = out.parent / f'Leica-camera-0.{version}-build{version}-KernelSU.zip'
prior_version = max([110] + [int(p.name[3:]) for p in base.glob('ksu[0-9]*')
    if p.name[3:].isdigit() and int(p.name[3:]) < version
    and (p / f'Leica-camera-0.{int(p.name[3:])}-build{int(p.name[3:])}-KernelSU.zip').exists()])
prior = base / f'ksu{prior_version}'
prior_zip = prior / f'Leica-camera-0.{prior_version}-build{prior_version}-KernelSU.zip'
if version > 117 and prior_zip.exists() and (prior / 'module/payload.sha256').read_bytes() == (out / 'payload.sha256').read_bytes():
    # Reuse the already-compressed, byte-identical payload and libraries.
    shutil.copyfile(prior_zip, archive)
    subprocess.run(['zip', '-q', '-d', str(archive), f'Leica-camera-0.{prior_version}-build{prior_version}.apk'], check=True)
    subprocess.run(['zip', '-q', '-r', '-u', str(archive), f'Leica-camera-0.{version}-build{version}.apk',
                    'module.prop', 'service.sh', 'session.sh', 'platform.sh', 'action.sh', 'diagnostics.sh', 'customize.sh', 'uninstall.sh', 'README.md', 'camera-install.sh', 'post-fs-data.sh', 'root-runtime.sh',
                    'runtime.sha256', '.guard-proof', 'install.sha256', 'controls.zip', 'editor-install.sh', 'original-editor.apk', 'source-scripts.json', 'scripts/native.js', 'scripts/awb-live.js', 'scripts/field.js', 'scripts/awb-ready.js', 'scripts/raw-cfa.js', 'scripts/color-diagnostics.js',
                    'bin/leica-loader', 'bin/leica-socket-label.so', 'harbo', 'profiles'], cwd=out, check=True)
else:
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file():
                z.write(p, str(p.relative_to(out)))
print(archive, flush=True)
# User delivery convention: every final KSU archive also lives in project zip/.
delivery = root.parents[1] / 'zip'
delivery.mkdir(exist_ok=True)
delivery_file = delivery / archive.name
assert not delivery_file.exists(), 'Do not overwrite a frozen delivery'
try:
    os.link(archive, delivery_file)
except OSError:
    shutil.copyfile(archive, delivery_file)
