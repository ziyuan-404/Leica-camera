#!/usr/bin/env python3
"""Build fail-closed ARM64 candidate; run mock host contracts, never vendor ELF."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import build_native_bootstrap as bootstrap
from check_legend_preview_original import elf
from check_snapshot_request_abi import elf_loads_and_id

ROOT = bootstrap.ROOT
LLVM = bootstrap.LLVM
SRC = Path(__file__).with_name('native_null_private_abi.c')
CHECK = SRC.with_name('check_native_null_private_abi.c')
EV = ROOT/'evidence/native-null-private-resume-20261008'
OUT = EV/'libnezha28_native_null_private_abi_blocked.so'

def run(*args):
    try:
        return subprocess.check_output([str(x) for x in args], text=True, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(error.output or f'Command failed: {args[0]}') from error

def loaded_bytes(raw):
    off = struct.unpack_from('<Q', raw, 32)[0]
    step, count = struct.unpack_from('<HH', raw, 54)
    loads = [struct.unpack_from('<IIQQQQQQ', raw, off+i*step) for i in range(count)]
    loads = [p for p in loads if p[0] == 1]
    mapped = bytearray(max(p[3]+p[6] for p in loads))
    for p in loads:
        mapped[p[3]:p[3]+p[5]] = raw[p[2]:p[2]+p[5]]
    return mapped

def main():
    EV.mkdir(parents=True, exist_ok=True)
    # Reuse the existing exact bootstrap checks with a separate output destination.
    # Never overwrite the established bootstrap artifact or frozen v75.
    bootstrap.OUT = EV/'bootstrap-reference-built.so'
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        bootstrap.main()
    (EV/'bootstrap-check.log').write_text(log.getvalue())
    source = SRC.read_text()
    pattern = r'\{(DIR "[^"]+"|"[^"]+"),"([0-9a-f]+)",\{([^}]+)\},(0x[0-9a-f]+),(0x[0-9a-f]+),(\d+),\{(.*?)\}\}'
    specs = re.findall(pattern, source)
    assert len(specs) == 6 and 'ABI_SPECS' not in source
    rows, evidence = [], []
    for index, (path, bid, methods, connect, fnv, count, slot_text) in enumerate(specs):
        name = re.search(r'([^/"]+\.so)', path)[1]
        folder = 'preloadplugins' if '.offcam' in name else 'plugins'
        actual = ROOT/'src/nezha28-native/odm/lib64/camera'/folder/name
        row = elf(actual); rows.append(row)
        assert row[1] == bid
        method = [int(x, 16) for x in methods.split(',')]
        expected = {(0, va+0x20) for symbol, va in row[2] if symbol.startswith('_ZTV') and va
                    and int.from_bytes(row[4](va+0x20, 8), 'little') == method[0]}
        expected |= {(method.index(rel['value']+rel['addend']), va) for va, rel in row[3].items()
                     if rel['type'] == 257 and rel['value']+rel['addend'] in method
                     and rel['value']+rel['addend'] != 0}
        slots = {(int(kind), int(va, 16)) for kind, va in re.findall(r'\{(\d),(0x[0-9a-f]+)\}', slot_text+'}')}
        assert slots == expected and len(slots) == int(count)
        rel_text = run(LLVM/'llvm-readelf', '-rW', actual)
        for kind, va in slots:
            line = next(x for x in rel_text.splitlines() if x.startswith(f'{va:016x} '))
            assert ('R_AARCH64_RELATIVE' if kind == 0 else 'R_AARCH64_ABS64') in line
        assert dict(row[2])['miviconnect'] == int(connect, 16)
        wrapper = row[4](method[0], 0x1d0)
        h = 0x811c9dc5
        for byte in wrapper:
            h = ((h ^ byte)*0x1000193) & 0xffffffff
        assert h == int(fnv, 16) and wrapper[:16].hex() == '3f2303d5ff4303d1fd7b0aa9f55b00f9'
        assert wrapper[0x64:0x68].hex() == '60020012'  # AND W0,W19,#1: bool.
        if index < 3:
            assert row[4](method[1], 16).hex() == '3f2303d5e923b96dfd7b01a9fc6f02a9'
            assert row[4](method[2], 16).hex() == ('3f2303d5ffc304d1eb2b0b6de9230c6d' if index == 2 else '3f2303d5fd7bbaa9fc6f01a9fa6702a9')
        evidence.append(dict(path=str(actual), runtimePath=(path.strip('"') if index != 5 else '/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/'+name),
            buildId=bid, sha256=hashlib.sha256(row[0]).hexdigest(), methods=method,
            connect=int(connect,16), wrapperFnv1a=h, slots=sorted(slots)))
    target = elf(bootstrap.FILES[0]); rows.append(target)
    for _, va, guard in re.findall(r'\{(ENGINE),(0x[0-9a-f]+),"([0-9a-f]{32})"\}', source):
        assert target[4](int(va,16),16).hex() == guard
    native_returns = [(0,0x2f370,'14008012'),(1,0x350cc,'14008012'),(2,0x28e58,'14008012'),
                      (0,0x3320c,'3c008052'),(1,0x38f68,'3c008052'),(2,0x2ccf4,'3c008052')]
    for index, va, instruction in native_returns:
        assert rows[index][4](va,4).hex() == instruction
    assert target[4](0x1546e4,4).hex() == 'a0013fd6' and target[4](0x11ede8,4).hex() == '60013fd6'
    helpers = [SRC.with_name('legend_final_selector.c'), SRC.with_name('m9_dlopen_shim.c')]
    with tempfile.TemporaryDirectory(prefix='nezha28-null-abi-') as directory:
        tmp = Path(directory)
        for i, row in enumerate(rows):
            (tmp/f'{i}.bin').write_bytes(loaded_bytes(row[0]))
        for macro, name in [([], 'production-refusal'), (['-DLEICA_ABI_HOST_CONTRACT=1'], 'host-contract')]:
            executable = tmp/name
            run('cc','-std=c11','-Wall','-Wextra','-Werror','-O2',*macro,CHECK,*helpers,'-o',executable)
            run(executable,tmp)
    run(LLVM/'aarch64-linux-android35-clang','-std=c11','-shared','-nostdlib','-ffreestanding','-fno-builtin',
        '-fno-stack-protector','-funwind-tables','-fvisibility=hidden','-mbranch-protection=none','-mno-outline-atomics',
        '-Wall','-Wextra','-Werror','-O2','-Wl,--build-id=sha1,--no-undefined,-Bsymbolic-functions,-z,relro,-z,now,-z,max-page-size=16384',SRC,*helpers,'-o',OUT)
    dynamic = run(LLVM/'llvm-readelf','-dW',OUT)
    assert '(NEEDED)' not in dynamic and '(INIT_ARRAY)' not in dynamic
    assert not run(LLVM/'llvm-nm','--dynamic','--undefined-only',OUT).strip()
    assert '.eh_frame' in run(LLVM/'llvm-readelf','-SW',OUT)
    assert 'leica_' not in run(LLVM/'llvm-readelf','-rW',OUT)
    raw = OUT.read_bytes(); _, build_id = elf_loads_and_id(raw)
    exports = [line.split()[-1] for line in run(LLVM/'llvm-nm','--dynamic','--defined-only',OUT).splitlines()]
    assert {'leica_abi_prepare','leica_abi_arm','leica_abi_ready','leica_abi_disable','leica_abi_stats','leica_abi_blockers'} <= set(exports)
    baseline = json.loads((EV/'baseline.json').read_text())
    for path, item in baseline.items():
        if Path(path) != SRC:
            assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == item['sha256'], path
    report = dict(passed=True, offlineOnly=True, deviceAccess=False, vendorElfExecuted=False,
        deployed=False, nativeAbiImplementedForDeployment=False, readyMask=0, productionPrepareError=22,
        runtimeBlockers=['Original C++ exceptions and partial construction have no C-frame cleanup.',
                         'Shadow-body and nested-container retention across original return is not proven.',
                         'Before future publication: full-entry active counts, per-index acquire/release, readable spans, and request failure callbacks must be closed.'],
        artifact=str(OUT), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), buildId=build_id,
        arm64=True, api=35, needed=[], undefinedSymbols=[], constructors=False, nativeUnwindInformation=True,
        sourceElfs=evidence, sourceSlots=37, verifiedReturnRegisters=dict(mia='bool',pre=-1,request=1),
        hostChecks=['production prepare refuses before pin/protect; externally supplied mask7 is rejected',
            'wrong target/source paths and mismatched original slot refuse before pin/protect',
            '37 exact mock data slots published, read back, protections restored; duplicate arm rejected',
            'NULL-private string/metadata/map/vector clones preserve original objects and typed source returns',
            'move/nonmove Mia cleanup and matching pre/request destructors use original helper contracts',
            'non-NULL private, malformed shapes and unknown/wrong target callers never reach source',
            'stop performs no page/pin lookup or hot unload; target-sized objects stay rejected',
            'host publication never yields ready_mask7; Android build has no HOST_CONTRACT macro'],
        preservedBaseline=baseline, sourceSha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [SRC,CHECK,Path(__file__),*helpers]},
        limits=['Host uses mock vendor functions only; it does not execute Android/vendor instructions.',
                'No Android loader/device compatibility, preview, capture, continuity, image quality or feature acceptance was run.',
                'No provider installer/loading entry, APK or KernelSU ZIP was created.'])
    OUT.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ['passed','offlineOnly','artifact','bytes','sha256','buildId','readyMask','productionPrepareError','sourceSlots','verifiedReturnRegisters','hostChecks','runtimeBlockers']},indent=2))

if __name__ == '__main__':
    main()
