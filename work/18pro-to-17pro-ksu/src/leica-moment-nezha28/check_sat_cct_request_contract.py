#!/usr/bin/env python3
"""Offline exact target ELF evidence for a future request-scoped SAT CCT observer."""
import hashlib
import json
import struct

from check_real_cct_videoexif import ROOT, SPECS, elf_loads_and_id, plt_name, read_va

SITES = {
    'target_awb_core': [
        (0x1c3ed0, [0xb9400108, 0xf9433d29, 0xf8687920, 0x97fd2265], 'GetParam uses header cameraId to select actual AWBCore and call its method'),
        (0x1c3ee0, [0x2a1f03f3], 'Global GetParam ignores method return and sets outer status zero'),
        (0x1c3f84, [0xb9400108, 0xf9433d29, 0xaa1403e2, 0xf8687928, 0xaa0803e0, 0x97fd17de], 'Process selects same camera-indexed AWBCore table'),
        (0x1ca1fc, [0xd10143ff, 0xf9000bf7, 0xa90257f6, 0xa9034ff4], 'Whole AWBProcess method entry, no midfunction hook proposed'),
        (0x1ca224, [0xf94002a8, 0xf9400a80, 0xf9400501, 0x97fcea70], 'Process input header+8 sets this+10 manager requestId before algorithm'),
        (0x1ca2a0, [0xaa1403e0, 0xaa1303e1, 0x97fcf15a], 'Offline branch publishes current output after processing'),
        (0x1c7bdc, [0xd10483ff, 0xfd0063ea, 0x6d0d23e9, 0xa90e5ffc], 'Whole AWBGetParam method entry'),
        (0x1c7c3c, [0xb9400a68], 'MiAWBGetParam type at+8'),
        (0x1c7e84, [0xf9401268, 0xb4000828, 0xf9400a80, 0x97fd0364], 'Type7 uses output pointer+20 and manager VideoExif getter'),
        (0x1c7e98, [0xaa0003e1, 0x52802482, 0x52802494, 0xaa0803e0, 0x97fd0e0a, 0xb9002a74], 'Copies0x124B and publishes output byte count at+28'),
        (0x1dc7d0, [0xb903a801], 'Manager SetCameraID stores u32+3a8'),
        (0x1dc7dc, [0xb943a800], 'Manager GetCameraID reads same u32+3a8'),
        (0x1dc7e4, [0xf901d801], 'Manager SetRequestId stores u64+3b0'),
        (0x1dc7f0, [0xf941d800], 'Manager GetRequestId reads same u64+3b0'),
        (0x1ddf20, [0xb9442000], 'Manager raw skip-current-frame flag+420'),
        (0x1dcb3c, [0x91237000, 0xd65f03c0], 'VideoExif is manager+8dc; SAT CCT is additional+88'),
    ],
    'target_core': [
        (0x155bcd0, [0xd503233f, 0xd10583ff, 0xa9107bfd, 0xa9116ffc], 'Whole OEM GetData method entry boundary'),
        (0x155c64c, [0x5298580b, 0x8b1b0280, 0x72a0002b, 0x52800061, 0x8b0b0282, 0x52802483, 0x9400178f], 'Original OEM type3 VideoExif destination this+1c2c0 size0x124'),
        (0x1560c60, [0xd503233f, 0xa9ba7bfd, 0xa9016ffc, 0xa90267fa], 'Whole OEM PublishData method entry boundary'),
        (0x1560ca8, [0xb9425309], 'Payload type count+250'),
        (0x1560d64, [0x91032313], 'Payload data-entry pointer array+c8'),
        (0x1560da8, [0xb8404688, 0x7100b11f, 0x54001460, 0x7100ad1f], 'Original payload type2b selection'),
        (0x1560dbc, [0xf8777a6b, 0xb4fffe8b, 0xf940017c, 0xb40058dc, 0xb9435f93], 'Type2b entry pointer then OEM info; cameraId+35c'),
        (0x15619d8, [0xf9400787], 'Original OEM requestId+8 logged independently of VideoExif bytes'),
    ],
}

def main():
    files, result_sites = {}, []
    for name, sites in SITES.items():
        spec = SPECS[name]
        path = ROOT / spec['path']
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == spec['sha256'], name + ' SHA'
        loads, build = elf_loads_and_id(data)
        assert build == spec['buildId'], name + ' BuildID'
        files[name] = data
        for va, words, meaning in sites:
            raw = struct.pack('<' + 'I' * len(words), *words)
            assert read_va(data, loads, va, len(raw)) == raw, (name, hex(va), meaning)
            result_sites.append({'file': name, 'va': hex(va), 'bytes': raw.hex(), 'meaning': meaning})
    targets = [(0x104bf0, '_ZN19CAWBCoreDataManager12SetRequestIdEm'),
               (0x10c870, '_ZN7AWBCore11AWBGetParamEP13MiAWBGetParam'),
               (0x109f10, '_ZN7AWBCore10AWBProcessEP17MiAWBProcessInputP18MiAWBProcessOutput'),
               (0x108c20, '_ZN19CAWBCoreDataManager15GetAWBVideoExifEv')]
    for address, symbol in targets:
        assert plt_name(files['target_awb_core'], address) == symbol
    result = {'passed': True, 'offlineOnly': True, 'phoneAccess': False, 'nativeExecuted': False,
              'liveHookImplemented': False, 'metadataWritten': False, 'sites': result_sites,
              'pltSymbolsResolved': [{'va': hex(a), 'symbol': s} for a, s in targets],
              'layout': {'coreManagerPointer': 'this+0x10', 'managerCameraIdU32': 'manager+0x3a8',
                         'managerRequestIdU64': 'manager+0x3b0', 'managerSkipFlagU32': 'manager+0x420',
                         'managerVideoExif': 'manager+0x8dc', 'SATCctU32': 'VideoExif+0x88',
                         'processHeaderPointer': 'input+0', 'headerCameraIdU32': 'header+0',
                         'headerRequestIdU64': 'header+8', 'getParamTypeU32': 'getParam+8',
                         'getParamOutputPointer': 'getParam+0x20', 'getParamReturnedBytesU32': 'getParam+0x28',
                         'OEMPayloadCountU32': 'payload+0x250', 'OEMPayloadTypes': 'payload+0',
                         'OEMPayloadEntryPointers': 'payload+0xc8', 'OEMInfoRequestIdU64': 'OEMInfo+8',
                         'OEMInfoCameraIdU32': 'OEMInfo+0x35c'},
              'ordinaryAwbCctIsDistinct': True, 'videoExifFirst8BytesAreNotRequestId': True,
              'sameRequestConsumerMetadataAssociationProven': False,
              'limits': ['GetParam copies current manager VideoExif without checking its requested requestId.',
                         'Global GetParam status0 alone is insufficient: it discards inner method status.',
                         'Actual getter7 invocation in still captures has not been observed; a zero-match trial is meaningful.',
                         'A future producer observer must compare camera/request identities before and after the original call and record the raw skip flag.',
                         'No latest-value cache may feed asynchronously delayed source ST.',
                         'Matching producer/OEM IDs still does not prove how source request MiMetadata carries the same identity.']}
    out = ROOT / 'evidence/leica-moment-nezha28/phone-integration/sat-cct-request-contract-static-check.json'
    out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'passed': True, 'sites': len(result_sites), 'output': str(out)}))

if __name__ == '__main__':
    main()
