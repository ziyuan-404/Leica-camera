#!/usr/bin/env python3
"""Resolve reviewed native entry points from each OS4.0.2.0 ELF, offline only."""
import hashlib
import io
from elftools.elf.elffile import ELFFile
import json
from pathlib import Path
import struct
import subprocess
import sys
from audit_series_engine import E, image, normalized, audit
from audit_series_pruner import audit as audit_pruner
from check_legend_preview_original import elf
from check_ota_call_targets import check, signed

OLD = E/'leica-moment-nezha28/phone-integration'
HIDDEN = (0x111b20, 0x111ca0, 0x1548c0, 0x10ac30, 0xb2be0, 0x111a70, 0x1ca8c0)
CORE_CHECKS = [(0x351870,16),(0x1597900,16),(0x1438290,16),(0x158ada0,16),
               (0x5fa520,64),(0xaf4330,64),(0x15f53d4,8),(0x1318850,172),
               (0x1319d10,40),(0x131a2f0,48),(0x15f5570,28),(0x15f5ab0,8)]


def write(path, value):
    path.write_text(json.dumps(value, indent=2)+'\n')


def contracts(bundle):
    core = elf(bundle/'odm/lib64/hw/camera.qcom.core.so')
    original = elf(OLD/'target-camera.qcom.core.so')
    rows = []
    for va, size in CORE_CHECKS+[(0x155c890,16)]:
        assert core[4](va,size) == original[4](va,size), ('core window',hex(va))
        rows.append(dict(va=hex(va),bytes=size,unchanged=True))
    wrappers = {}
    for file, table, entries in [('com.xiaomi.stats.awb.so',0x18060,
                                 [0x8fc0,0x8620,0x8390,0x8d80,0x89c0]),
                                 ('com.xiaomi.stats.aec.so',0x36ca0,[])]:
        a=elf(OLD/'target-awb-20261008'/file)
        b=elf(bundle/'odm/lib64/camera/components'/file)
        def memory(im,va,n):
            obj=ELFFile(io.BytesIO(im[0]))
            segment=next(s for s in obj.iter_segments() if s['p_type']=='PT_LOAD' and s['p_vaddr']<=va and va+n<=s['p_vaddr']+s['p_memsz'])
            offset=va-segment['p_vaddr']; available=max(0,min(n,segment['p_filesz']-offset))
            return im[0][segment['p_offset']+offset:segment['p_offset']+offset+available]+bytes(n-available)
        assert memory(a,table,48)==memory(b,table,48), ('CHI interface initial data',file)
        # Static relocation identities protect pointer tables even if zero bytes match.
        oldrels={k-table:v for k,v in a[3].items() if table<=k<table+48}
        newrels={k-table:v for k,v in b[3].items() if table<=k<table+48}
        assert oldrels==newrels, ('CHI interface relocations',file)
        for addr in entries:
            assert a[4](addr,16)==b[4](addr,16), (file,hex(addr))
        oldtext=ELFFile(io.BytesIO(a[0])).get_section_by_name('.text').data()
        newtext=ELFFile(io.BytesIO(b[0])).get_section_by_name('.text').data()
        if file.endswith('.awb.so'):
            assert oldtext==newtext
        wrappers[file]=dict(oldBuildId=a[1],newBuildId=b[1],table=hex(table),
                           tableBytesUnchanged=True,tableRelocationsUnchanged=True,
                           entryGuards=[hex(x) for x in entries],
                           completeFileUnchanged=a[0] == b[0],textUnchanged=oldtext==newtext,
                           oldTextSha256=hashlib.sha256(oldtext).hexdigest(),
                           newTextSha256=hashlib.sha256(newtext).hexdigest(),
                           targetAlgorithmEquivalenceVerified=oldtext==newtext,
                           targetAlgorithmCalledByAecLoader=False if file.endswith('.aec.so') else None)
    return dict(coreBuildId=core[1],coreWindows=rows,wrappers=wrappers,runtimeTested=False)


def chi_query(path):
    im, _, _ = image(path)
    query=dict(im[2])['chi_hal_query_oem_vendortag']
    assert im[4](query,4).hex()=='5f2403d5'
    tables=[]
    for offset in range(0,36,4):
        a,b=struct.unpack('<II',im[4](query+offset,8))
        if a&0x9f000000==0x90000000 and b&0xffc00000==0x91000000 and (a&31)==((b>>5)&31):
            page=((query+offset)&~4095)+(signed(((a>>5)&0x7ffff)*4+((a>>29)&3),21)<<12)
            table=page+((b>>10)&4095)
            assert struct.unpack('<QI',im[4](table,12))[1]==291
            tables.append(table)
    assert len(tables)==1
    return dict(symbol='chi_hal_query_oem_vendortag',query=hex(query),table=hex(tables[0]),
                queryBytes=im[4](query,40).hex(),sha256=hashlib.sha256(im[0]).hexdigest(),
                evidence='exported-symbol-and-decoded-ADRP-ADD')


def prepare(device, bundle=None):
    legacy_bundle = bundle is None
    bundle = Path(bundle) if bundle is not None else E/f'install-20261015/os4020-{device}'
    out=bundle/'adapted';out.mkdir(parents=True, exist_ok=True)
    old,_,fdes=image(OLD/'target-libmialgoengine.so')
    new,_,newfdes=image(bundle/'odm/lib64/libmialgoengine.so')
    rows=[]
    for addr in HIDDEN:
        size=fdes[addr]; words=normalized(old[4](addr,size))
        candidates=[]
        for target,length in newfdes.items():
            if size==length:
                different=sum(a!=b for a,b in zip(words, normalized(new[4](target,size))))
                candidates.append(dict(new=hex(target),differentInstructions=different))
        candidates.sort(key=lambda r:(r['differentInstructions'],int(r['new'],16)))
        assert candidates and (len(candidates)==1 or candidates[0]['differentInstructions']<candidates[1]['differentInstructions']), ('ambiguous candidate',hex(addr))
        # The existing engine auditor checks the atomic helper's feature-byte load exactly.
        assert candidates[0]['differentInstructions'] == (1 if addr == 0x1ca8c0 else 0), ('changed helper',hex(addr),candidates[0])
        rows.append(dict(old=hex(addr),bytes=size,candidates=candidates[:3],
                         searchedFdes=len(newfdes),sameSizeCandidates=len(candidates)))
    write(bundle/'engine-function-candidates.json',rows)
    audit(device,bundle)
    addresses=json.loads((out/'engine-addresses.json').read_text())['addresses']
    roots=[(int(a,16),int(r['new'],16)) for a,r in addresses.items() if 'bytes' in r]
    write(out/'engine-call-targets.json',check(OLD/'target-libmialgoengine.so',bundle/'odm/lib64/libmialgoengine.so',roots))
    engine=json.loads((out/'engine-addresses.json').read_text())
    for row in engine['addresses'].values():
        if 'bytes' in row:
            row['branchTargetsReviewed']=True
    engine['remaining']=['sensor mode and CFA routing on device', 'platform runtime guards', 'device session and images']
    write(out/'engine-addresses.json',engine)
    write(out/'pruner-relocations.json',audit_pruner(bundle/'odm/lib64/libmialgoengine_custom.so'))
    write(out/'native-contracts.json',contracts(bundle))
    write(out/'chi-query-table.json',chi_query(bundle/'odm/lib64/hw/com.qti.chi.override.so'))
    if legacy_bundle:
        subprocess.run([sys.executable, str(Path(__file__).with_name('port_legend_tags.py')),
                        '--device', device+'-os4020'], check=True)
    print(device,'native offline checks passed; runtime untested')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device',choices=('pudding','popsicle'))
    args=parser.parse_args()
    for device in (args.device,) if args.device else ('pudding','popsicle'):
        prepare(device)
