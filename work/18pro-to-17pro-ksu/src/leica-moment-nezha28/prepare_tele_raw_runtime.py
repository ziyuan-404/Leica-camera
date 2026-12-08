#!/usr/bin/env python3
"""Reproduce the tested private long-tele RAW runtime; never deploy or build ZIP."""
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'evidence/leica-moment-nezha28'
TODAY = EVIDENCE / 'resume-20261010'
BASE = EVIDENCE / 'resume-20261009/gamma-raw-fix/native-static-capacity.js'
PRIVATE = '/data/vendor/camera/leica-moment-nezha28/raw-original-100/'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(out):
    out.mkdir()
    source = BASE.read_text()
    start = source.index('const isolatedFactorySpec=') + len('const isolatedFactorySpec=')
    spec, count = json.JSONDecoder().raw_decode(source[start:])
    group = next(g for g in spec['groups'] if g['name'] == 'raw_original_100')
    parser = next(r for r in group['files'] if r['file'] == 'libcom.xiaomi.debug.so')
    data = Path(parser['source']).read_bytes()
    assert digest(data) == parser['sha256']
    old = b'/odm/etc/camera/xiaomi/aispsensormodesettings.json\0'
    new = b'/data/vendor/lc/aispsensormodesettings.json\0'
    assert data.count(old) == 1 and len(new) <= len(old)
    patched = data.replace(old, new + bytes(len(old) - len(new)))
    # Patch the private file before dlopen: this parser initializes in ELF startup.
    (out / 'libcom.xiaomi.debug.so').write_bytes(patched)
    parser['path'] = PRIVATE + 'tele-sensor/libcom.xiaomi.debug.so'
    parser['sha256'] = digest(patched)
    deps = json.loads((TODAY / 'sr-dependencies/manifest.json').read_text())
    for row in deps:
        assert digest((TODAY / 'sr-dependencies' / row['file']).read_bytes()) == row['sha256']
        row['path'] = PRIVATE + row['file']
    group['files'] = [parser] + deps + [r for r in group['files'] if r is not parser]
    source = source[:start] + json.dumps(spec) + source[start + count:]
    source = source.replace(PRIVATE + 'libcom.xiaomi.debug.so', parser['path'])
    marker = "   if(group.name==='nezha28_asd'&&file.file==='com.xiaomi.plugin.asd.so'){"
    assert source.count(marker) == 1
    source = source.replace(marker, """   if(group.name==='raw_original_100'&&file.file==='libmialgo_hdsr_sr.so'){
    const p=m.base.add(0x18a5fc),old='mialgo_hdsr_config.json';
    if(p.readCString()!==old)throw Error('SR config basename guard');
    const page=p.and(ptr(-Process.pageSize)),protection=Process.findRangeByAddress(p).protection;
    if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('SR config protection');
    try{p.writeUtf8String('leica_sr_config.json');}finally{Memory.protect(page,Process.pageSize,protection);}
    send({event:'private-sr-original-config',file:'leica_sr_config.json',targetNoiseCalibration:true});
   }
""" + marker)
    (out / 'native-runtime.js').write_text(source)

    # The hardware JSON contains line comments. Strip only comments outside strings.
    raw = (TODAY / 'active-aisp-sensor.json').read_text()
    raw = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*',
                 lambda m: '' if m[0].startswith('//') else m[0], raw)
    sensors = json.loads(raw)
    rows = sensors['CameraIdList']['CameraId']
    tele = next(r for r in rows if r['PhysicalId'] == 5)
    assert tele['BayerPattern'] == 2
    original_rows = copy.deepcopy(rows)
    rows[rows.index(next(r for r in rows if r['PhysicalId'] == 2))] = dict(copy.deepcopy(tele), PhysicalId=2)
    assert [r for r in rows if r['PhysicalId'] != 2] == [r for r in original_rows if r['PhysicalId'] != 2]
    (out / 'aispsensormodesettings.json').write_text(json.dumps(sensors, indent=2) + '\n')

    official = json.loads((TODAY / 'sr-config-source/odm/etc/camera/mialgo_hdsr_config.json').read_text())
    actual = json.loads((TODAY / 'target-hdsr-config.json').read_text())
    config = copy.deepcopy(official)
    calibrations = []
    for role, values in config['ellc']['DenoiseArgs'].items():
        for key, value in actual['ellc']['DenoiseArgs'][role].items():
            if key.endswith('noiseArgs'):
                values[key] = copy.deepcopy(value)
                calibrations.append(role + '/' + key)
        assert values['use_evp'] == official['ellc']['DenoiseArgs'][role]['use_evp']
    (out / 'leica_sr_config.json').write_text(json.dumps(config, indent=2) + '\n')
    manifest = {'baseSha256': digest(BASE.read_bytes()), 'targetNoiseCalibration': calibrations,
                'phoneParserPath': parser['path'], 'manualColorChanges': False,
                'files': {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())}}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    # The generation must reproduce the exact runtime already exercised on phone.
    assert (out / 'native-runtime.js').read_bytes() == (TODAY / 'native-tele-sr-config-trial.js').read_bytes()
    assert (out / 'leica_sr_config.json').read_bytes() == (TODAY / 'leica_sr_config.json').read_bytes()
    assert json.loads((out / 'aispsensormodesettings.json').read_text()) == json.loads((TODAY / 'tele-smartae-config/aispsensormodesettings.json').read_text())
    print('PASS: reproduced tested RAW runtime, private parser, original policy and actual calibration')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output', type=Path)
    prepare(cli.parse_args().output)
