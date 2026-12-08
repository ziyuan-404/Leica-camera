#!/usr/bin/env python3
"""Check XY and X-only MIPI10 phase shifts, frozen compatibility, and diagnostic bytes."""
import ctypes
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent
PROJECT = SRC.parents[1]
WORK = SRC.parents[2]

HARNESS = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "raw_cfa_phase_shift.c"

static unsigned get10(const uint8_t *row, unsigned x) {
    size_t g = (size_t)(x / 4) * 5;
    unsigned lane = x % 4;
    return ((unsigned)row[g + lane] << 2) | ((row[g + 4] >> (2 * lane)) & 3u);
}

static void put10(uint8_t *row, unsigned x, unsigned value) {
    size_t g = (size_t)(x / 4) * 5;
    unsigned lane = x % 4;
    row[g + lane] = (uint8_t)(value >> 2);
    row[g + 4] = (uint8_t)((row[g + 4] & ~(3u << (2 * lane))) | ((value & 3u) << (2 * lane)));
}

static unsigned ramp(unsigned width, unsigned x, unsigned y, unsigned seed) {
    return (seed + y * width + x) & 1023u;
}

static int run_shift(uint8_t *p, size_t size, unsigned width, unsigned height,
                     size_t stride, unsigned dx, unsigned dy) {
    if (dx && dy) return raw_cfa_phase_shift(p, size, width, height, stride);
    if (dx) return raw_cfa_phase_shift_x(p, size, width, height, stride);
    return 0;
}

static void check_geometry(unsigned width, unsigned height, unsigned padding,
                           unsigned seed, unsigned dx, unsigned dy) {
    size_t packed = (size_t)(width / 4) * 5;
    size_t stride = packed + padding;
    size_t size = (size_t)height * stride + 3;
    uint8_t frame[128], before[128];
    assert(size <= sizeof frame);
    memset(frame, 0xa5, sizeof frame);
    for (unsigned y = 0; y < height; y++)
        for (unsigned x = 0; x < width; x++)
            put10(frame + (size_t)y * stride, x, ramp(width, x, y, seed));
    memcpy(before, frame, sizeof frame);

    assert(run_shift(frame, size, width, height, stride, dx, dy));
    for (unsigned y = 0; y < height; y++) {
        unsigned sy = dy ? (y + 1 < height ? y + 1 : y - 1) : y;
        for (unsigned x = 0; x < width; x++) {
            unsigned sx = dx ? (x + 1 < width ? x + 1 : x - 1) : x;
            assert(get10(frame + (size_t)y * stride, x) ==
                   get10(before + (size_t)sy * stride, sx));
        }
        assert(!memcmp(frame + (size_t)y * stride + packed,
                       before + (size_t)y * stride + packed, padding));
    }
    assert(!memcmp(frame + (size_t)height * stride,
                   before + (size_t)height * stride, 3));
}

static void check_impulse(unsigned dx, unsigned dy) {
    const unsigned width = 8, height = 4, stride = 13;
    uint8_t frame[height * stride];
    memset(frame, 0, sizeof frame);
    put10(frame + 1 * stride, 3, 1023);
    assert(run_shift(frame, sizeof frame, width, height, stride, dx, dy));
    assert(get10(frame + (dy ? 0 : 1) * stride, 2) == 1023);
    unsigned found = 0;
    for (unsigned y = 0; y < height; y++)
        for (unsigned x = 0; x < width; x++)
            found += get10(frame + y * stride, x) == 1023;
    assert(found == 1);
}

static void check_low_bytes(unsigned dx, unsigned dy) {
    const unsigned width = 8, height = 2, padding = 3, stride = 13;
    const size_t packed = 10;
    uint8_t frame[height * stride], before[height * stride];
    for (unsigned lowByte = 0; lowByte < 256; lowByte++) {
        memset(frame, 0xa5, sizeof frame);
        for (unsigned y = 0; y < height; y++) {
            uint8_t *row = frame + y * stride;
            for (unsigned x = 0; x < width; x++) {
                unsigned groupLow = x < 4 ? lowByte : 255 - lowByte;
                unsigned sample = (((lowByte + y * 71 + x * 29) & 0xffu) << 2) |
                                  ((groupLow >> (2 * (x % 4))) & 3u);
                put10(row, x, sample);
            }
            assert(row[4] == lowByte && row[9] == 255 - lowByte);
        }
        memcpy(before, frame, sizeof frame);
        assert(run_shift(frame, sizeof frame, width, height, stride, dx, dy));
        for (unsigned y = 0; y < height; y++) {
            unsigned sy = dy ? (y + 1 < height ? y + 1 : y - 1) : y;
            for (unsigned x = 0; x < width; x++) {
                unsigned sx = dx ? (x + 1 < width ? x + 1 : x - 1) : x;
                assert(get10(frame + y * stride, x) == get10(before + sy * stride, sx));
            }
            assert(!memcmp(frame + y * stride + packed,
                           before + y * stride + packed, padding));
        }
    }
}

static void check_invalid_no_write(void) {
    uint8_t frame[128], before[128];
    memset(frame, 0x5a, sizeof frame);
    memcpy(before, frame, sizeof frame);
    for (unsigned xOnly = 0; xOnly < 2; xOnly++) {
        int (*shift)(uint8_t *, size_t, unsigned, unsigned, size_t) =
            xOnly ? raw_cfa_phase_shift_x : raw_cfa_phase_shift;
        assert(!shift(NULL, sizeof frame, 4, 2, 5));
        assert(!shift(frame, sizeof frame, 0, 2, 5));
        assert(!shift(frame, sizeof frame, 6, 2, 10));
        assert(!shift(frame, sizeof frame, 4, 1, 5));
        assert(!shift(frame, sizeof frame, 4, 3, 5));
        assert(!shift(frame, sizeof frame, 4, 2, 4));
        assert(!shift(frame, 9, 4, 2, 5));
        assert(!shift(frame, sizeof frame, 16388, 2, sizeof frame));
        assert(!shift(frame, sizeof frame, 4, 16386, 5));
    }
    assert(!memcmp(frame, before, sizeof frame));
}

int main(void) {
    const unsigned widths[] = {4, 8};
    const unsigned heights[] = {2, 4};
    for (unsigned wi = 0; wi < 2; wi++)
        for (unsigned hi = 0; hi < 2; hi++)
            for (unsigned seed = 0; seed < 256; seed++) {
                check_geometry(widths[wi], heights[hi], 3, seed, 1, 1);
                check_geometry(widths[wi], heights[hi], 3, seed, 1, 0);
            }
    check_geometry(4, 2, 0, 17, 1, 1);
    check_geometry(4, 2, 0, 17, 1, 0);
    check_impulse(1, 1);
    check_impulse(1, 0);
    check_low_bytes(1, 1);
    check_low_bytes(1, 0);
    check_invalid_no_write();
    return 0;
}
'''


def c_function(source, name):
    start = source.index('int raw_cfa_phase_shift(')
    brace = source.index('{', start)
    depth = 0
    for end in range(brace, len(source)):
        if source[end] == '{':
            depth += 1
        elif source[end] == '}':
            depth -= 1
            if depth == 0:
                body = source[start:end + 1]
                return body.replace('int raw_cfa_phase_shift(', f'int {name}(', 1)
    raise AssertionError('unterminated frozen phase-shift function')


def check_frozen_xy_full_frame(directory):
    frozen = PROJECT / 'evidence/leica-moment-nezha28/resume-20261010/ksu226/module/profiles/popsicle-os4020/scripts/raw-cfa.js'
    match = re.search(r'^const nativeSource=(".*");$', frozen.read_text(), re.M)
    if not match:
        raise AssertionError('frozen 226 Popsicle CFA helper missing')
    old_native = json.loads(match[1])
    old_phase = c_function(old_native, 'frozen_raw_cfa_phase_shift')
    old_source = directory / 'frozen-phase.c'
    old_source.write_text('#include <stdint.h>\n#include <stddef.h>\n' + old_phase + '\n')
    check_source = directory / 'full-frame.c'
    check_source.write_text(r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
int frozen_raw_cfa_phase_shift(uint8_t *, size_t, unsigned, unsigned, size_t);
int raw_cfa_phase_shift(uint8_t *, size_t, unsigned, unsigned, size_t);
int main(void) {
    const unsigned width=4096, height=3072;
    const size_t stride=5120, size=(size_t)height*stride;
    uint8_t *old_frame=malloc(size), *new_frame=malloc(size);
    assert(old_frame && new_frame);
    for (size_t i=0;i<size;i++) old_frame[i]=(uint8_t)(i*37u+i/31u+19u);
    memcpy(new_frame,old_frame,size);
    assert(frozen_raw_cfa_phase_shift(old_frame,size,width,height,stride));
    assert(raw_cfa_phase_shift(new_frame,size,width,height,stride));
    assert(memcmp(old_frame,new_frame,size)==0);
    free(old_frame);free(new_frame);return 0;
}
''')
    binary = directory / 'full-frame'
    subprocess.run([
        'cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
        str(SRC / 'raw_cfa_phase_shift.c'), str(old_source), str(check_source),
        '-o', str(binary),
    ], check=True)
    subprocess.run([str(binary)], check=True)


def check_diagnostic_x_reference(directory):
    evidence = WORK / 'os4040-20261017/camera-new-photos'
    if not (evidence / 'IMG_20261017_191945-ultra-GRBG-phase-diagnostic.jpg').is_file():
        raise AssertionError('cloud-tested Popsicle ultra-wide diagnostic input is missing')
    sys.path.insert(0, str(evidence))
    from diagnose_saved_phase import SOURCE, decrypt_fast, sha
    from prepare_ultra_grbg_diagnostic import OUTPUT, undo_logged_full_transform
    from inspect_raw_parity import attachments, wire
    sys.path.insert(0, str(SRC))
    from check_legend_preview_original import elf

    original_parts = attachments(SOURCE.read_bytes())
    candidate_parts = attachments(OUTPUT.read_bytes())
    meta = wire(original_parts['Legend.M9.meta'])
    filename = meta[1][0]
    sdk = PROJECT / 'src/nezha28-native/odm/lib64/libmialgo_rawembedder.so'
    sdk_content, _, _, _, read = elf(sdk)
    if sha(sdk_content) != '4d0f38a8cd741be547c706efb1d6f6971e6da9c27fffad2c5ad9571268725f36':
        raise AssertionError('rawembedder key source differs from diagnostic evidence')
    key_format = read(0x240872, 100).split(b'\0')[0]
    key = key_format.replace(b'%s', filename.split(b'\0')[0])[:254]
    source_plain = decrypt_fast(original_parts['Legend.M9'], key)
    candidate_plain = decrypt_fast(candidate_parts['Legend.M9'], key)
    pre_transform, _ = undo_logged_full_transform(source_plain)

    shared = directory / ('phase-shift.dylib' if sys.platform == 'darwin' else 'phase-shift.so')
    link_mode = ['-dynamiclib'] if sys.platform == 'darwin' else ['-shared', '-fPIC']
    subprocess.run([
        'cc', '-std=c11', '-O2', *link_mode,
        str(SRC / 'raw_cfa_phase_shift.c'), '-o', str(shared),
    ], check=True)
    symbols = subprocess.run(['nm', '-g', str(shared)], check=True, text=True,
                             stdout=subprocess.PIPE).stdout.splitlines()
    exported = sorted(line.split()[-1].lstrip('_') for line in symbols
                      if 'raw_cfa_phase_shift' in line.split()[-1])
    if exported != ['raw_cfa_phase_shift', 'raw_cfa_phase_shift_x']:
        raise AssertionError(f'unexpected exported phase functions: {exported}')
    native = ctypes.CDLL(str(shared)).raw_cfa_phase_shift_x
    native.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint,
                       ctypes.c_uint, ctypes.c_size_t]
    native.restype = ctypes.c_int
    buf = ctypes.create_string_buffer(pre_transform, len(pre_transform))
    if native(buf, len(pre_transform), 4096, 3072, 5120) != 1:
        raise AssertionError('production X phase shift rejected the measured RAW')
    actual = bytes(buf.raw)
    if actual != candidate_plain:
        mismatch = next(i for i, (a, b) in enumerate(zip(actual, candidate_plain)) if a != b)
        raise AssertionError(f'production X output differs from cloud-tested diagnostic at byte {mismatch}')
    print('PASS: Popsicle ultra X phase output matches the cloud-tested diagnostic RAW exactly')


def main():
    with tempfile.TemporaryDirectory(prefix='phase-shift-check-') as directory:
        root = Path(directory)
        source = root / 'check.c'
        binary = root / 'check'
        source.write_text(HARNESS)
        subprocess.run([
            'cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
            '-I', str(SRC), str(source), '-o', str(binary),
        ], check=True)
        subprocess.run([str(binary)], check=True)
        check_frozen_xy_full_frame(root)
        check_diagnostic_x_reference(root)
    print('PASS: XY/X geometry, impulses, all low-byte values, padding, reflect101 edges, invalid/no-write, and frozen XY full-frame byte equality')


if __name__ == '__main__':
    main()
