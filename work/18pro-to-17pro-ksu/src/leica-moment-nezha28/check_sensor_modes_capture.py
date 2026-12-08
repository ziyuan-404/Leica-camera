#!/usr/bin/env python3
"""Check the captured live mode table before treating mode IDs as portable."""
import json
import struct
from check_snapshot_request_abi import ROOT


def main():
    path = ROOT / 'evidence/leica-moment-nezha28/resume-20261009/target-sensor-modes-readonly3/messages.jsonl'
    records = [json.loads(line) for line in path.read_text().splitlines()]
    events = [r['payload'] for r in records if r.get('payload', {}).get('event') == 'target-physical-sensor-modes']
    assert len(events) == 1 and events[0]['readOnly']
    cameras = events[0]['cameras']
    assert [(c['camera'], c['status'], c['count']) for c in cameras] == [(0,0,39),(1,0,8),(2,0,12),(3,0,15)]
    for camera in cameras:
        assert len(camera['modes']) == camera['count']
        for index, mode in enumerate(camera['modes']):
            raw = bytes.fromhex(mode['raw'])
            assert len(raw) == 0x800
            assert struct.unpack_from('<I', raw, 4)[0] == mode['index'] == index
            for field, offset in [('width',0x14),('height',0x18),('fps',0x38),('remosaicType',0x4c)]:
                assert struct.unpack_from('<I', raw, offset)[0] == mode[field]
    mode = cameras[0]['modes'][37]
    assert (mode['width'], mode['height'], mode['fps']) == (1280,720,480)
    assert not any((m['width'],m['height']) == (5888,4166) for m in cameras[0]['modes'])
    print('Captured target main mode37 is 1280x720@480; source crop mode37 is not the same contract.')
    print('No mode ID substitution or output routing performed.')


if __name__ == '__main__':
    main()
