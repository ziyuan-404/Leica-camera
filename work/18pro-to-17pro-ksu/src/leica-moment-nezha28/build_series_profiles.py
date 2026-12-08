#!/usr/bin/env python3
"""Attach fingerprint-selected profiles to a freshly staged experimental module."""
import copy
import hashlib
import io
import json
import re
import shutil
import tarfile
import tempfile
import subprocess
from pathlib import Path
from prepare_tele_smartae_config import adapt, check_original, SOURCE
from prepare_series_runtime import check_snapshot_script
from prepare_m9_tmc_pair import pair,check_code

ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'evidence'


def read_json(path):
    text=re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*',lambda m:'' if m[0].startswith('//') else m[0],path.read_text())
    return json.loads(text)


def add_bytes(archive,name,data):
    assert name.startswith(('data/vendor/lcpref/','data/vendor/lcaec/','data/vendor/lc/',
                            'data/vendor/camera/leica-moment-nezha28/config-delta/'))
    assert '..' not in Path(name).parts
    info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644
    archive.addfile(info,io.BytesIO(data))


def attach(out, only_new=False, tele_mode32=False, bundles_override=None):
    profiles=out/'profiles'
    bundles=[]
    if not only_new:
        profiles.mkdir()
        pandora=profiles/'pandora';pandora.mkdir()
        for name in ('stock-native.sha256','stock-config.sha256','chi-override.so'):
            shutil.copyfile(out/name,pandora/name)
        shutil.copytree(out/'scripts',pandora/'scripts')
        (pandora/'core.sha256').write_text('07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a\n')
        bundles = [(device, E/'install-20261011/device-bundles'/device) for device in ('pudding','popsicle')]
        bundles.append(('pandora-os4020', E/'install-20261015/os4020-pandora'))
    if bundles_override is None:
        bundles.extend((device+'-os4020', E/'install-20261015'/('os4020-'+device)) for device in ('pudding','popsicle'))
    else:
        assert only_new, 'Explicit bundles must not rebuild frozen profiles'
        assert all(name in ('pudding-os4040', 'popsicle-os4040') for name, _ in bundles_override)
        bundles = list(bundles_override)
    for device, bundle in bundles:
        dst=profiles/device;dst.mkdir()
        shutil.copytree(bundle/'adapted/scripts-candidate',dst/'scripts')
        if device == 'pandora-os4020':
            from prepare_ultra_cfa_candidate import main as prepare_ultra_cfa
            prepare_ultra_cfa()
            shutil.copyfile(bundle/'adapted/ultra-cfa-candidate.js', dst/'scripts/raw-cfa.js')
        elif device.endswith(('-os4020', '-os4040')):
            from prepare_series_cfa import generate
            generate(device.split('-os')[0], bundle, 'OS4040' if device.endswith('-os4040') else 'OS4020')
            shutil.copyfile(bundle/'adapted/raw-cfa-candidate.js', dst/'scripts/raw-cfa.js')
            shutil.copyfile(bundle/'adapted/coverage.json', dst/'cfa-coverage.json')
        native=dst/'scripts/native.js'
        if not device.endswith(('-os4020', '-os4040')):
            paired,code=pair(native.read_text())
            native.write_text(paired)
            with tempfile.TemporaryDirectory() as folder:
                check_code(code,Path(folder))
        else:
            candidate=json.loads((bundle/'adapted/runtime-candidate.json').read_text())
            assert candidate['baseVersion']==205 and not candidate['manualColorCalibration']
            assert hashlib.sha256(native.read_bytes()).hexdigest()==candidate['files']['native.js']
            if device == 'pandora-os4020' and tele_mode32:
                from prepare_m9_tele_mode32 import prepare as prepare_m9_tele_mode32
                native.write_text(prepare_m9_tele_mode32(native.read_text()))
        subprocess.run(['node','--check',str(native)],check=True)
        check_snapshot_script((dst/'scripts/awb-live.js').read_text(), bundle)
        from prepare_awb_session_scope import patch_script
        awb = dst/'scripts/awb-live.js'
        awb.write_text(patch_script(awb.read_text()))
        subprocess.run(['node', '--check', str(awb)], check=True)
        shutil.copyfile(bundle/'adapted/chi-legend-ei-tags.so',dst/'chi-override.so')
        odm=bundle/'odm'
        (dst/'core.sha256').write_text(hashlib.sha256((odm/'lib64/hw/camera.qcom.core.so').read_bytes()).hexdigest()+'\n')
        for group,base in [('native',odm),('config',odm/'etc/camera')]:
            files=sorted((odm/'lib64').rglob('*')) if group=='native' else sorted(base.rglob('*'))
            (dst/f'stock-{group}.sha256').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(base))+'\n' for p in files if p.is_file()))
        with tarfile.open(dst/'payload-extra.tar','w') as tar:
            for directory in ('lcpref','lcaec'):
                for path in sorted((bundle/'adapted'/directory).glob('*.bin')):
                    add_bytes(tar,'data/vendor/'+directory+'/'+path.name,path.read_bytes())
            hardware=read_json(odm/'etc/camera/smartae_hardware_config.json')
            ultratele='ULTRATELE' in hardware['SENSOR_CONFIG']
            for path in sorted(SOURCE.glob('*.json')):
                if not (path.name.startswith('smartae') or path.name=='xiaomismartaeconfig.json'):continue
                original=read_json(path);result=copy.deepcopy(original)
                if ultratele:
                    changes=[];adapt(result,changes);check_original(original,result)
                if path.name=='smartae_hardware_config.json':
                    for key in ('SENSOR_CONFIG','FULLSIZE_QUAD'):
                        result[key]=copy.deepcopy(hardware[key])
                add_bytes(tar,'data/vendor/lc/'+path.name,(json.dumps(result,indent=2)+'\n').encode())
            sensors=read_json(odm/'etc/camera/xiaomi/aispsensormodesettings.json')
            rows=sensors['CameraIdList']['CameraId']
            if ultratele:
                tele=next(r for r in rows if r['PhysicalId']==5)
                index=next(i for i,r in enumerate(rows) if r['PhysicalId']==2)
                rows[index]=dict(copy.deepcopy(tele),PhysicalId=2)
            assert len({r['PhysicalId'] for r in rows})==len(rows)
            add_bytes(tar,'data/vendor/lc/aispsensormodesettings.json',(json.dumps(sensors,indent=2)+'\n').encode())
            original=read_json(E/'leica-moment-nezha28/resume-20261010/sr-config-source/odm/etc/camera/mialgo_hdsr_config.json')
            actual=read_json(odm/'etc/camera/mialgo_hdsr_config.json')
            for role,values in original['ellc']['DenoiseArgs'].items():
                for key,value in actual['ellc']['DenoiseArgs'][role].items():
                    if key.endswith('noiseArgs'):values[key]=copy.deepcopy(value)
            add_bytes(tar,'data/vendor/camera/leica-moment-nezha28/config-delta/leica_sr_config.json',(json.dumps(original,indent=2)+'\n').encode())
        (dst/'profile.json').write_text(json.dumps(dict(device=device,experimental=True,
            deviceTested=False,identity='actual ELF and configuration fingerprints',
            manualProColorCalibrationCopied=not device.endswith(('-os4020', '-os4040')),
            m9MainGainFactors=None if device.endswith(('-os4020', '-os4040')) else dict(red=.99, blue=1.06)),indent=2)+'\n')

