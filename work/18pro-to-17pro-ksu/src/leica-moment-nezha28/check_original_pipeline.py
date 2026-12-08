#!/usr/bin/env python3
"""Verify original Nezha graphs/assets and the independent native M9 trial."""
import hashlib
import json
from pathlib import Path
import re
import sys
import zlib

TASK = Path(__file__).resolve().parents[2]
SOURCE = TASK / 'src/nezha28-native/odm'
OUT = TASK / 'evidence/leica-moment-nezha28'
sys.path.insert(0, str(TASK / 'src/header-tail-research/static'))
from inspect_layout import inspect


def main():
    graphs = []
    for name, sha, counts, effect in [
        ('legendsnapshot', '0b7e2f46a454ed4143b6dd0850467673910eb3da0ec5b8b6f2461abdabf6ac13', (29, 43), 'StyleTransInstance0'),
        ('legendmonopansnapshot', '9f71d2d989462d015891262f6b0163f62b51e6a6275575011dde9cf9c5be6937', (26, 38), 'FilmnoiseInstance0'),
    ]:
        path = SOURCE / 'etc/camera/xiaomi' / (name + '.json')
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
        graph = json.loads(path.read_text())
        nodes, links = graph['NodesList']['Node'], graph['PortLinkages']['Link']
        assert graph['PipelineName'] == name and (len(nodes), len(links)) == counts
        names = {n['NodeInstance'] for n in nodes}
        assert len(names) == len(nodes)
        for edge in links:
            assert all(edge[side]['NodeInstance'] in names | {'SourceBuffer0', 'SinkBuffer0'} for side in ('SrcPort', 'DstPort'))
        edges = {(e['SrcPort']['NodeInstance'], e['SrcPort']['PortId'], e['DstPort']['NodeInstance'], e['DstPort']['PortId']) for e in links}
        if name == 'legendsnapshot':
            assert ('BayerRaw2YuvInstanceForRGB', 0, effect, 0) in edges
            assert (effect, 0, 'DepurpleInstance0', 0) in edges
        else:
            assert ('LeicaFilterInstance0', 0, 'virtualInstanceForM3', 0) in edges
            assert ('virtualInstanceForM3', 0, effect, 0) in edges
            assert ('virtualInstanceForM3', 1, 'jpegrAggrInstance', 9) in edges
            assert (effect, 0, 'WatermarkInstance0', 0) in edges
        plugins = sorted({n['NodeName'] for n in nodes if n['NodeName'] != 'com.xiaomi.plugin.virtual'})
        for plugin in plugins:
            assert any((SOURCE / 'lib64/camera' / kind / (plugin + '.so')).is_file()
                       for kind in ['plugins', 'dynamicplugins', 'preloadplugins']), plugin
        for feature in graph['FeaturePipelineList']['FileName']:
            json.loads((path.parent / feature['FeaturePipelineFile']).read_text())
        graphs.append({'name': name, 'sha256': sha, 'nodes': len(nodes), 'links': len(links), 'plugins': plugins, 'camera_pipeline_tested': False})
    models = []
    for path in sorted((SOURCE / 'etc/camera/styletrans').glob('*.minn')):
        assert zlib.decompress((path.parent / 'compressed' / path.name).read_bytes()) == path.read_bytes()
        report, _ = inspect(path)
        assert all(next(r for r in h['records'] if r['tag'] == 'Sz')['uint32_values'][3] == 81 for h in report['pickle_headers'])
        models.append({'name': path.name, 'sha256': report['source_sha256'], 'arch': 81})
    assert len(models) == 3
    log = (OUT / 'm9-native/private-device-trial.log').read_text()
    trial = json.loads((OUT / 'm9-native/private-device-run.json').read_text())
    assert trial['exit_code'] == 0 and not trial['camera_pipeline_invoked']
    for item in ['privateMountPropagationDisabled=1', 'standaloneBackendCreate=0', 'standaloneDeviceCreate=0', 'initStatus=0 handlePresent=1',
                 'runStatus=0', 'guards=1 inputChanged=0', 'unitStatus=0 handleCleared=1',
                 'standaloneDeviceFree=0 standaloneBackendFree=0', 'libraryClosed=1']:
        assert item in log, item
    assert int(re.search(r'yDifferentFromInput=(\d+)', log)[1]) > 0
    native = (OUT / 'm9-native/private-device-logcat.txt').read_text()
    for stage in ['duration of styletrans is', 'duration of colorfix is', 'duration of aivs release is']:
        assert stage in native
    assert 'exception process, return input data' not in native
    (OUT / 'verified-contract.json').write_text(json.dumps({'graphs': graphs, 'models': models,
        'm9_native_processing_passed': True, 'm9_camera_pipeline_passed': False,
        'm3_camera_pipeline_passed': False}, indent=2) + '\n')
    print('PASS: original M9/M3 graphs, branches, plugins/features; 3 unchanged V81 models; real M9 processing/guards/cleanup')


if __name__ == '__main__':
    main()
