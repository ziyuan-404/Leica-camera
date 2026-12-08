#!/usr/bin/env python3
"""Validate the delivery archive, its payload scope, and exact tested scripts."""
import hashlib
import json
import sys
import tarfile
import re
import zipfile
import io
from pathlib import Path
from prepare_series_runtime import check_snapshot_script


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()


def main():
    path = Path(sys.argv[1]).resolve()
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), 'Duplicate ZIP entries'
        assert all(not n.startswith('/') and '..' not in Path(n).parts for n in names)
        assert archive.testzip() is None
        for manifest in ('runtime.sha256', 'install.sha256', 'payload.sha256'):
            for row in archive.read(manifest).decode().splitlines():
                expected, name = row.split('  ', 1)
                with archive.open(name) as stream:
                    assert digest(stream) == expected, name
        props = dict(row.split('=', 1) for row in archive.read('module.prop').decode().splitlines())
        if int(props['versionCode']) >= 140:
            import subprocess, tempfile
            key=Path(__file__).resolve().parents[4]/'sh/.leica-signing/public.der'
            with tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)
                (folder/'input').write_bytes(b'LCIDX1\n'+archive.read('runtime.sha256'))
                (folder/'proof').write_bytes(archive.read('.guard-proof'))
                subprocess.run(['openssl','pkey','-pubin','-inform','DER','-in',str(key),'-out',str(folder/'public.pem')],check=True,capture_output=True)
                subprocess.run(['openssl','dgst','-sha256','-verify',str(folder/'public.pem'),'-signature',str(folder/'proof'),str(folder/'input')],check=True,capture_output=True)
            assert b'com.kobbin.leicaflavor.P' in archive.read('service.sh')
            assert all('private.pem' not in name and '.leica-signing' not in name for name in names)
        assert props['version'] == '0.' + props['versionCode'] and int(props['versionCode']) > 110
        assert props['author'] == '酷安kobbin'
        if int(props['versionCode']) >= 205:
            session = archive.read('session.sh').decode()
            gate = session.index('  wait_camera_service\n')
            assert gate < session.index('  am force-stop --user 0 com.android.camera',gate) < session.index('  am start -W',gate)
            assert 'CAMERA_SERVICE_ENUMERATED' in session
        if int(props['versionCode']) >= 204:
            session = archive.read('session.sh').decode()
            assert session == Path(__file__).with_name('ksu_session.sh').read_text()
            assert '--display 0 -a android.media.action.STILL_IMAGE_CAMERA --ez leica_runtime_warmup true' in session
        if int(props['versionCode']) >= 183:
            assert archive.read('scripts/color-diagnostics.js').decode() == Path(__file__).with_name('color_diagnostics.js').read_text()
            assert b'LeicaColorDiag:I' in archive.read('diagnostics.sh')
            assert b'color-diagnostics.txt' in archive.read('diagnostics.sh')
            assert b'COLOR_DIAGNOSTICS_UNAVAILABLE' in archive.read('session.sh')

        assert ('ready:$target:' + props['version']) in archive.read('service.sh').decode()
        if int(props['versionCode']) >= 131:
            diagnostics = archive.read('diagnostics.sh').decode()
            assert diagnostics == Path(__file__).with_name('ksu_diagnostics.sh').read_text()
            assert '  diagnostics.sh\n' in archive.read('runtime.sha256').decode()
            assert '-r 1024 -n 2 -s LeicaFlavor:I LeicaToneRoute:I LeicaGammaAudit:I' in diagnostics
            if int(props['versionCode']) >= 145:
                assert 'LeicaNativeEvents:I' in diagnostics
            assert 'tail -c 524288' in diagnostics and any(f'tail -n {limit}' in diagnostics for limit in (400, 800))
            assert 'flock "$RUNDIR/diagnostics-export.lock"' in diagnostics
            assert 'flock -n "$RUNDIR/diagnostics.lock"' in diagnostics
            assert "trap 'kill \"$logger\" 2>/dev/null || true' EXIT" in diagnostics
            assert '[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ]' in diagnostics
            assert 'sleep 20' in diagnostics
            assert diagnostics.index('tar -czf') < diagnostics.index('cp "$RUNDIR/diagnostic-export.tar.gz"') < diagnostics.index('mv -f "$target.tmp" "$target"')
            service = archive.read('service.sh').decode()
            if int(props['versionCode']) >= 132:
                assert service.index('flock -n 9') < service.index('nohup sh "$MODDIR/diagnostics.sh"')
                assert '9>&- &' in service
            else:
                assert service.index('flock -n "$RUNDIR/service.lock"') < service.index('nohup sh "$MODDIR/diagnostics.sh"')
            assert b'"$MODDIR/diagnostics.sh" export' in archive.read('action.sh')
        if int(props['versionCode']) >= 117:
            session = archive.read('session.sh').decode()
            assert session.index('load_one field') < session.index('load_one tele-awb')
            assert 'load_one tele-aec' not in session
            assert 'scripts/tele-aec.js' not in names
            assert b'"AEC_Arbitration"' in archive.read('scripts/field.js')
        if int(props['versionCode']) >= 130:
            assert b'echo initializing >' in archive.read('service.sh')
            assert b'waiting-camera:$target:open-camera-and-complete-first-guide' in archive.read('session.sh')
            for prefix in ('', 'profiles/pandora/', 'profiles/pudding/', 'profiles/popsicle/'):
                script = archive.read(prefix + 'scripts/awb-live.js').decode()
                assert script.count('for(let i=0;i<1200;i++)') == 1
                assert 'not ready after 300s' in script
            assert archive.read('bin/leica-loader') == (Path(__file__).resolve().parents[2] / 'runtime/frida-core-android/leica-loader').read_bytes()
        if int(props['versionCode']) >= 134:
            source = Path(__file__).resolve().parent
            gate = archive.read('scripts/awb-ready.js').decode()
            assert gate == (source / 'ksu_awb_ready.js').read_text()
            assert archive.read('scripts/raw-cfa.js').decode().startswith((source / 'raw_cfa_layout.js').read_text())
            session = archive.read('session.sh').decode()
            gate_lifetime = 'retain' if int(props['versionCode']) >= 137 else 'temporary'
            warm = session.index('"$MODDIR/scripts/awb-ready.js" ' + gate_lifetime)
            if int(props['versionCode']) >= 148:
                loader = (source / 'ksu_loader.c').read_text()
                assert 'g_atomic_int_get(&ready)' in loader
                assert 'g_main_context_iteration(NULL, FALSE)' in loader
                assert 'g_spawn_async' not in loader
                stop = session.index('stop_camera\n', warm) if int(props['versionCode']) >= 155 else session.index('am force-stop com.android.camera', warm)
                assert warm < stop < session.index('load_one awb-live')
                assert 'failure-last.txt' in session and 'failure-last.txt' in diagnostics
            elif int(props['versionCode']) >= 144:
                loader = (source / 'ksu_loader.c').read_text()
                assert 'camera-stop-start' in loader and 'camera-stop-wait' in loader
                assert loader.index('waitpid(camera_stop') < loader.index('frida_script_eternalize_sync')
                assert 'LOADER_PHASE' in loader and 'LOADER_FAILED' in loader
                assert 'failure-last.txt' in session and 'failure-last.txt' in diagnostics
            else:
                stop = session.index('stop_camera\n', warm) if int(props['versionCode']) >= 155 else session.index('am force-stop com.android.camera', warm)
                assert warm < stop < session.index('load_one awb-live')
            raw_load = '"$RAW_CFA_SCRIPT" retain' if 'RAW_CFA_SCRIPT=$SCRIPTDIR/raw-cfa.js' in session else '"$MODDIR/scripts/raw-cfa.js" retain'
            assert session.index('load_one field') < session.index(raw_load) < session.index('load_one tele-awb')
            assert '[ "$PROFILE_DIR" = "$MODDIR/profiles/pandora" ]' in session
            assert '  scripts/raw-cfa.js\n' in archive.read('runtime.sha256').decode()
            assert '  scripts/awb-ready.js\n' in archive.read('runtime.sha256').decode()
        if int(props['versionCode']) >= 124:
            bundles = Path(__file__).resolve().parents[2] / 'evidence/install-20261011/device-bundles'
            for device in ('pandora', 'pudding', 'popsicle'):
                prefix = 'profiles/' + device + '/'
                assert len(archive.read(prefix + 'core.sha256').strip()) == 64
                assert archive.read(prefix + 'stock-native.sha256')
                assert archive.read(prefix + 'stock-config.sha256')
                if device == 'pandora':
                    assert archive.read(prefix + 'scripts/native.js') == archive.read('scripts/native.js')
                    continue
                profile = json.loads(archive.read(prefix + 'profile.json'))
                assert profile['m9MainGainFactors'] == dict(red=.99, blue=1.06)
                assert profile['experimental'] and not profile['deviceTested']
                if int(props['versionCode']) >= 128:
                    check_snapshot_script(archive.read(prefix+'scripts/awb-live.js').decode(), bundles/device)
                if int(props['versionCode']) >= 149:
                    series_native = archive.read(prefix+'scripts/native.js').decode()
                    series_code = json.JSONDecoder().raw_decode(series_native.split('const nativeColor=new CModule(',1)[1])[0]
                    assert 'return profile == 7 && lens == 1 && (name == 4 || name == 6);' in series_code
                    assert 'm9-target-ltm-tmc-selected' in series_native
                manifest = json.loads((bundles/device/'adapted/tuning-manifest.json').read_text())
                expected = {'data/vendor/' + row['file']: row['outputSha256'] for row in manifest['files']}
                wide = [r for r in manifest['files'] if r['file'].startswith('lcpref/') and '_wide_' in r['file']]
                assert wide and all(r['calibration']['red'] == .99 and r['calibration']['blue'] == 1.06 and r['calibration']['changedRecords'] == 1 for r in wide)
                seen = set()
                with archive.open(prefix+'payload-extra.tar') as stream, tarfile.open(fileobj=stream, mode='r|') as extra:
                    for item in extra:
                        assert item.isfile() and '..' not in Path(item.name).parts
                        assert item.name.startswith(('data/vendor/lcpref/', 'data/vendor/lcaec/', 'data/vendor/lc/', 'data/vendor/camera/leica-moment-nezha28/config-delta/'))
                        assert item.name not in seen
                        seen.add(item.name)
                        if item.name in expected:
                            assert digest(extra.extractfile(item)) == expected[item.name], item.name
                assert set(expected) <= seen
        if int(props['versionCode']) >= 127:
            session = archive.read('session.sh').decode()
            servers = [line for line in session.splitlines() if '"$MODDIR/bin/frida-server" --' in line]
            assert len(servers) == 2 and all('--disable-preload' in line for line in servers)
        if int(props['versionCode']) >= 192:
            assert 'bin/leica-socket-label.so' in names
            assert all('LD_PRELOAD="$MODDIR/bin/leica-socket-label.so"' in line for line in servers)
            assert 'u:object_r:tmpfs:s0|u:object_r:frida_memfd:s0)' in session
            assert 'chcon "$agent_original_label" "$agent"' in session
        installer = archive.read('customize.sh').decode()
        if int(props['versionCode']) >= 173:
            assert 'active && /^Allowed user IDs:/ {active=0}' in archive.read('session.sh').decode()
            assert 'a && /^Allowed user IDs:/ {a=0}' in archive.read('service.sh').decode()
            assert 'print; exit' not in archive.read('camera-install.sh').decode()
        if int(props['versionCode']) >= 170:
            source = Path(__file__).resolve().parent
            assert archive.read('root-runtime.sh') == (source / 'ksu_root_runtime.sh').read_bytes()
            assert archive.read('uninstall.sh') == (source / 'ksu_uninstall.sh').read_bytes()
            assert '--repair' in archive.read('service.sh').decode()
            assert '--uninstall' in archive.read('uninstall.sh').decode()
            assert 'APATCH' in installer
            with zipfile.ZipFile(io.BytesIO(archive.read('controls.zip'))) as controls:
                assert set(controls.namelist()) == {n for n in names if '/' not in n and n.endswith('.sh')}
                for name in controls.namelist():
                    assert controls.read(name) == archive.read(name)
                    assert ('  ' + name + '\n') in archive.read('runtime.sha256').decode()
            assert 'Active Camera Clients:' in archive.read('session.sh').decode()
        if int(props['versionCode']) >= 164:
            source = Path(__file__).resolve().parent
            for name, original in [('camera-install.sh', 'ksu_camera_install.sh'), ('post-fs-data.sh', 'ksu_post_fs_data.sh')]:
                assert archive.read(name) == (source / original).read_bytes()
                assert ('  ' + name + '\n') in archive.read('runtime.sha256').decode()
            assert 'camera_prepare_preload' in installer
            assert 'camera_install_original' in installer
            assert 'camera_finish_install' in archive.read('service.sh').decode()
            assert 'setprop ' not in archive.read('post-fs-data.sh').decode()
            adapter = f'Leica-camera-{props["version"]}-build{props["versionCode"]}.apk'
            with zipfile.ZipFile(io.BytesIO(archive.read(adapter))) as apk:
                dex = apk.read('classes.dex')
                assert b'NEZHA_UPDATE_DISABLED startup/settings check; upgrade preference hidden' in dex
                assert b'rr.i' in dex
        assert f'install_apk "$MODPATH/Leica-camera-{props["version"]}-build{props["versionCode"]}.apk"' in installer
        assert f'Leica camera {props["version"]}' in installer
        service = archive.read('service.sh').decode()
        if int(props['versionCode']) >= 177:
            editor = archive.read('editor-install.sh').decode()
            assert editor == (Path(__file__).with_name('ksu_editor_install.sh')).read_text()
            assert hashlib.sha256(archive.read('original-editor.apk')).hexdigest() == '92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07'
            assert 'editor_pm install -r --user 0' in editor and 'pm clear' not in editor
            if int(props['versionCode']) >= 179:
                assert 'editor_pm uninstall -k --user 0 com.miui.mediaeditor' in editor
                assert 'editor_pm install -r -d --user 0' in editor and 'GALLERY_EDITOR_ROLLBACK_OK' in editor
                assert 'EDITOR_SIGNER=c9009d01' in editor and 'flock 8' in editor
            assert 'editor_prepare' in service and 'editor_prepare' in installer
            assert 'gallery_cache=/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml' in editor
            assert 'gallery-capabilities-before.xml' in editor
            if int(props['versionCode']) >= 219:
                # Holder ownership requires cleanup before child creation.
                assert service.index('trap controller_exit EXIT') < service.index('if ! camera_abi_supported') < service.index('if editor_prepare;') < service.index('if gallery_holder_start;')
                assert '--hold-editor-provider' in service and '9>&- &' in service
                assert 'holder_stop_owned' in service and 'gallery_holder_monitor' in service
                assert 'editor_provider_prewarm' not in editor
            else:
                assert service.index('if ! camera_abi_supported') < service.index('editor_prepare') < service.index('trap controller_exit EXIT')
        elif int(props['versionCode']) >= 135:
            assert '92049bff99de111fd59d3838d461019ea0c4b3b58a024ba9bf8da68df40c7e07' in service
            assert 'gallery_cache=/data/user/0/com.miui.gallery/shared_prefs/media_editor_capabilities.xml' in service
            assert 'gallery-capabilities-before.xml' in service
            assert service.index('if ! camera_abi_supported') < service.index('GALLERY_CAPABILITIES_REFRESHED') < (service.index("trap controller_exit EXIT") if int(props['versionCode']) >= 153 else service.index("trap 'setprop"))
            assert 'pm clear' not in service and 'rm -rf' not in service
        if int(props['versionCode']) >= 136:
            assert service.index('while [ "$(getprop sys.user.0.ce_available)" != true ]') < service.index('editor_prepare' if int(props['versionCode']) >= 177 else 'editor_apk=')
            assert 'echo waiting-unlock >' in service
        if int(props['versionCode']) == 138:
            assert '/system/bin/cmd package path --user 0 com.miui.mediaeditor' in service
            assert 'sleep 2' in service[service.index('editor_apk='):service.index('editor_sha=')]
        if 139 <= int(props['versionCode']) < 177:
            assert ('/data/app/*/com.miui.mediaeditor-*/*.apk' if int(props['versionCode']) >= 169 else '/data/app/*/com.miui.mediaeditor-*/base.apk') in service
            assert 'editor_sha=$candidate_sha' in service
            assert 'cmd package path' not in service
        assert 'ro.product.device' not in installer + service
        assert 'OS4.0.0.41' not in installer + service
        assert '作者：酷安kobbin' in installer
        assert 'camera_abi_supported' in installer and 'camera_abi_supported' in service
        assert 'unsupported:${ABI_REASON:-camera-abi}' in service
        install_marker = 'camera_install_original' if int(props['versionCode']) >= 164 else 'install_apk "$MODPATH/original-camera.apk"'
        assert installer.index('if ! camera_abi_supported') < installer.index('tar -xpf') < installer.index(install_marker)
        assert service.index('if ! camera_abi_supported') < service.index('am force-stop') < service.index('mount -t overlay')
        for name in names:
            if name.endswith(('.sh', '.md', '.prop', '.json', '.js')):
                assert b'codex' not in archive.read(name).lower(), name
        assert 'sepolicy.rule' not in names and 'system.prop' not in names
        for row in json.loads(archive.read('source-scripts.json')):
            data = archive.read('scripts/' + row['name'] + '.js')
            original = Path(row['source']).read_bytes()
            assert hashlib.sha256(original).hexdigest() == row['sha256']
            if int(props['versionCode']) >= 200 and row['name'] == 'native':
                from prepare_m3_tele_scene22 import prepare
                original = prepare(original.decode())[0].encode()
            if int(props['versionCode']) >= 196:
                from prepare_3a_isolation import transform_awb, transform_field
                if row['name'] == 'awb-live': original = transform_awb(original.decode()).encode()
                if row['name'] == 'field': original = transform_field(original.decode()).encode()
            if int(props['versionCode']) >= 194 and row['name'] == 'awb-live':
                # Only bounded progress messages were inserted into the source;
                # still compare every original algorithm byte after removing them.
                prefix, separator, driver = data.partition(b"\nrecv('leica-start'")
                prefix, inserted = re.subn(rb" send\(\{event:'native-awb-stage',stage:'[^']+'\}\);\n", b'', prefix)
                assert inserted == 11
                assert b"recv('leica-start',()=>{setImmediate(async()=>{try{" in data
                data = prefix + separator + driver
            assert data.startswith(original), row['name']
        prefixes = ('data/vendor/camera/leica-moment-nezha28/', 'data/vendor/camera/lcasdmodels/',
                    'data/vendor/lc/', 'data/vendor/lcaec/', 'data/vendor/lcpref/', 'data/vendor/lcawb/')
        count = 0
        calibration_checked = False
        exposure_checked = False
        delta = {}
        with archive.open('payload.tar') as stream, tarfile.open(fileobj=stream, mode='r|') as payload:
            for item in payload:
                assert (item.name + ('/' if item.isdir() else '')).startswith(prefixes), item.name
                assert '..' not in Path(item.name).parts and (item.isfile() or item.isdir()), item.name
                assert 'isolated-config-v84' not in item.name, 'Full configuration copy returned'
                prefix = 'data/vendor/camera/leica-moment-nezha28/config-delta/'
                if item.isfile() and item.name.startswith(prefix):
                    delta[item.name[len(prefix):]] = digest(payload.extractfile(item))
                if item.name == 'data/vendor/lcpref/pandora_sunny_stx9500u_wide_ii.bin' and int(props['versionCode']) >= 119:
                    expected = '8def847ceabb0adda4ff77aaadd3a6062758fe0fade3f302cbe3e624bd87d32b' if int(props['versionCode']) >= 123 else ('c86d347d427a023de3ed28c29470149a644055a8cf13db7fd9573f3c4f021d79' if int(props['versionCode']) >= 122 else '9aa655ae8cd3682e92880eb73db44c1b914d0678e62678ffc1091c7b9f6c6875')
                    assert digest(payload.extractfile(item)) == expected
                    calibration_checked = True
                if item.name == 'data/vendor/lcaec/pandora_sunny_stx9500u_wide_ii.bin' and int(props['versionCode']) >= 122:
                    assert digest(payload.extractfile(item)) == '97e0cd141df8cf0180255dd20357a1f1e3f8c8e56a5b20327937ef38c0206913'
                    exposure_checked = True
                count += 1
        audit = json.loads(path.with_name('slim-audit.json').read_text())
        assert delta == {r['name']: r['sha256'] for r in audit['delta']}
        assert len(delta) == 17 and len(audit['skipped']) == 582
        baseline = dict(row.split('  ', 1)[::-1] for row in archive.read('stock-config.sha256').decode().splitlines())
        assert all(baseline[r['name']] == r['sha256'] for r in audit['skipped'])
        assert count > 100
        if int(props['versionCode']) >= 119:
            assert calibration_checked
            expected = '8ed4056843257a806ceb7118afac8275b0208bacc04d27989a8b0cfcd4905718' if int(props['versionCode']) >= 129 else ('475e63b6dc1d1043d87a795e4fc9540663a9b3ada4122747028ad2b97c88e224' if int(props['versionCode']) >= 122 else '37fd79407c4605b0834fa8c81d0fd61b411108c2791583ca43f2d1ed0e1bf91d')
            if int(props['versionCode']) >= 200:
                from prepare_m3_tele_scene22 import prepare
                baseline = Path(__file__).resolve().parents[2] / 'evidence/leica-moment-nezha28/tone-20261012/native.js'
                assert hashlib.sha256(baseline.read_bytes()).hexdigest() == expected
                expected = hashlib.sha256(prepare(baseline.read_text())[0].encode()).hexdigest()
            assert hashlib.sha256(archive.read('scripts/native.js')).hexdigest() == expected
            if int(props['versionCode']) >= 122:
                assert exposure_checked
            field = archive.read('scripts/field.js')
            baseline_field = Path(__file__).with_name('field.js.s1cand').read_bytes() if int(props['versionCode']) >= 196 else field
            assert hashlib.sha256(baseline_field).hexdigest() == 'ca0aa4427aab0890b55262340d46143974b499697bca5d6d86940e3eee6a4507'
            if int(props['versionCode']) >= 196:
                from prepare_3a_isolation import transform_field
                assert field == transform_field(baseline_field.decode()).encode()
            assert 'action.sh' in names and b'DIFF $group' in archive.read('platform.sh')
        if int(props['versionCode']) >= 118:
            # Digitally zoomed Legend snapshots rendered black because the private
            # nezha28 libharbo is algo 2.1.6 while this device ships the 2.1.2
            # harbo_sr_config.json. The delivery must carry the matching original
            # harbo config plus the models it names, and service.sh must stage them.
            harbo = sorted(n for n in names if n.startswith('harbo/') and n.endswith('.minn'))
            assert len(harbo) == 17, harbo
            for name in harbo:
                assert archive.getinfo(name).file_size > 1000000, name
            config = archive.read('harbo/harbo_sr_config.json').decode()
            assert '"version": "algo_v2.1.6__p1_20260123"' in config
            models = set(re.findall(r'"(/odm/etc/camera/harbo_sr_p1_[^"]+\.minn)"', config))
            assert len(models) == 13
            for model in models:
                assert 'harbo/' + Path(model).name in names, model
            service = archive.read('service.sh').decode()
            assert 'size=420m,mode=755 leica-camera-config' in service
            assert 'cp "$MODDIR/harbo/harbo_sr_config.json" "$config_layer/"' in service
            assert 'cp "$MODDIR"/harbo/harbo_sr_p1_*.minn "$MODDIR"/harbo/harbo_o1_sr_tone.minn "$config_layer/"' in service
            assert not any(n.startswith('harbo') for n in names if n.endswith('.tar'))
    with path.open('rb') as stream:
        sha = digest(stream)
    path.with_suffix('.zip.sha256').write_text(sha + '  ' + path.name + '\n')
    print(json.dumps({'zip': str(path), 'sha256': sha, 'bytes': path.stat().st_size,
                      'payloadEntries': count, 'crcAndAllChecksums': 'PASS', 'exactTestedScripts': 'PASS'}))


if __name__ == '__main__':
    main()
