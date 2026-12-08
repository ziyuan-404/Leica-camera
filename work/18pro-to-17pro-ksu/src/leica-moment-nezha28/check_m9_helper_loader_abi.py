#!/usr/bin/env python3
"""Independent ELF/caller/namespace ABI review. No ADB or source ELF execution."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
LLVM = Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin')
SOURCE = Path(__file__).with_name('m9_dlopen_shim.c')
PLUGIN = ROOT / 'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so'
LIBDL = ROOT / 'evidence/gallery-v2-research/namespace/target-libdl.so'
OUT = ROOT / 'evidence/leica-moment-nezha28/m9-helper-loader-abi-review.json'


def output(*args):
    return subprocess.check_output([str(x) for x in args], text=True)


def readva(path, va, count):
    raw = path.read_bytes()
    phoff = struct.unpack_from('<Q', raw, 32)[0]
    stride, length = struct.unpack_from('<HH', raw, 54)
    for i in range(length):
        p = struct.unpack_from('<IIQQQQQQ', raw, phoff + i * stride)
        if p[0] == 1 and p[3] <= va and va + count <= p[3] + p[5]:
            start = p[2] + va - p[3]
            return raw[start:start + count]
    raise AssertionError(hex(va))


def word(path, va):
    return int.from_bytes(readva(path, va, 4), 'little')


def main():
    checks = []
    # BL writes the following instruction to LR; the PLT BR cannot replace it.
    for call, returned, instruction, flags in [(0xc2a4, 0xc2a8, 0x940004c7, 0xc294),
                                               (0xaed8, 0xaedc, 0x940009ba, 0xaed4)]:
        assert word(PLUGIN, call) == instruction and returned == call + 4
        imm = instruction & 0x3ffffff
        imm -= 0x4000000 if imm & 0x2000000 else 0
        assert call + imm * 4 == 0xd5c0
        assert word(PLUGIN, flags) == 0x52802041  # mov w1, #0x102
        checks.append({'kind': 'source-call-LR-flags', 'call': hex(call), 'LR': hex(returned)})
    assert readva(PLUGIN, 0xd5c0, 16).hex() == '100000f0119246f91082349120021fd6'
    assert readva(PLUGIN, 0x32df, 32) == b'/odm/lib64/libmetadataHelper.so\0'
    reloc = output(LLVM / 'llvm-readelf', '-rW', PLUGIN)
    assert re.search(r'^0000000000010d20\s+\S+\s+R_AARCH64_JUMP_SLOT\s+\S+\s+dlopen@LIBC', reloc, re.M)
    checks.append({'kind': 'source-PLT-GOT', 'PLT': '0xd5c0', 'GOT': '0x10d20', 'branch': 'br x17 preserves LR'})
    # Target public wrappers reveal the private linker ABI without guessing.
    assert word(LIBDL, 0x4028) == 0xd50320ff  # strip PAC from LR
    assert word(LIBDL, 0x402c) == 0xaa1e03e2  # mov x2,x30
    assert word(LIBDL, 0x4104) == 0xd50320ff
    assert word(LIBDL, 0x4108) == 0xaa1e03e3  # mov x3,x30
    checks.append({'kind': 'platform-caller-ABI', 'dlopen': 'path,flags,caller',
                   'android_dlopen_ext': 'public path,flags,ext; internal fourth arg caller'})
    with tempfile.TemporaryDirectory(prefix='m9-independent-abi-') as directory:
        directory = Path(directory)
        layout = directory / 'layout.c'
        layout.write_text('''#include <stddef.h>
#include <android/dlext.h>
_Static_assert(ANDROID_DLEXT_USE_NAMESPACE == 0x200, "namespace flag");
_Static_assert(sizeof(android_dlextinfo) == 48, "ext size");
_Static_assert(offsetof(android_dlextinfo, flags) == 0, "flags offset");
_Static_assert(offsetof(android_dlextinfo, library_namespace) == 40, "namespace offset");
''')
        output(LLVM / 'aarch64-linux-android35-clang', '-std=c11', '-fsyntax-only', layout)
        checks.append({'kind': 'NDK-target-ext-layout', 'bytes': 48, 'flags': 0x200, 'namespaceOffset': 40})
        so = directory / 'shim.so'
        output(LLVM / 'aarch64-linux-android35-clang', '-std=c11', '-shared', '-nostdlib', '-ffreestanding',
               '-fno-builtin', '-fno-stack-protector', '-fvisibility=hidden', '-mbranch-protection=none',
               '-mno-outline-atomics', '-Wall', '-Wextra', '-Werror', '-O2',
               '-Wl,--build-id=sha1,--no-undefined,-z,relro,-z,now,-z,max-page-size=16384', SOURCE, '-o', so)
        assert '(NEEDED)' not in output(LLVM / 'llvm-readelf', '-dW', so)
        assert not output(LLVM / 'llvm-nm', '-D', '--undefined-only', so).strip()
        assembly = output(LLVM / 'llvm-objdump', '-d', so)
        blocks = {}
        for _va, name, body in re.findall(r'^([0-9a-f]+) <(leica_m9_\w+)>:\n(.*?)(?=^\n[0-9a-f]+ <|\Z)',
                                         assembly, re.M | re.S):
            blocks[name] = body
        assert set(blocks) == {'leica_m9_configure', 'leica_m9_dlopen', 'leica_m9_helper_dlopen',
                               'leica_m9_disable', 'leica_m9_stats'}
        for name in ['leica_m9_dlopen', 'leica_m9_helper_dlopen']:
            body = blocks[name]
            assert 'xpaclri' in body and re.search(r'cmp\s+x8, x30', body)
            assert re.search(r'mov\s+x2, x30', body)
            assert len(re.findall(r'\bblr\s+x8', body)) == 2
            # No nested call can overwrite LR before comparison / forwarding.
            prefix = body.split('mov\tx2, x30')[0]
            assert not re.search(r'\bbl(?:r)?\s+', prefix)
            checks.append({'kind': 'native-wrapper-real-LR', 'entry': name,
                           'PACStripped': True, 'forwardedOriginalCaller': True, 'callbacks': False})
        helper = blocks['leica_m9_helper_dlopen']
        assert re.search(r'cmp\s+w1, #0x102', helper) and re.search(r'ccmp\s+x9, x30', helper)
        checks.append({'kind': 'native-helper-strict-guards', 'twoCallers': True, 'flags': 0x102})
        compiled_sha = hashlib.sha256(so.read_bytes()).hexdigest()
    record = {'passed': True, 'checks': checks, 'shimSourceSha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              'independentlyCompiledShimSha256': compiled_sha, 'sourceELFExecuted': False,
              'deviceExecuted': False, 'sourceHelperABIIdentityReplaced': False,
              'scope': 'Original call/PLT/GOT, platform caller ABI, target NDK ext layout, native wrapper machine code'}
    OUT.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'passed': True, 'checks': len(checks), 'independentlyCompiledShimSha256': compiled_sha}))


if __name__ == '__main__':
    main()
