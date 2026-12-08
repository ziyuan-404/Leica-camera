#!/usr/bin/env python3
"""Remove only the obsolete read-only GPU diagnostic from a verified runtime."""
import hashlib
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / 'work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261011-daylight'
def without_gpu_diagnostic(source):
    assert hashlib.sha256(source).hexdigest() == '63f5b550cc132ef88dba1ac8573b49566f3dd7f84df4f5ed61302ac1e92f5a4d'
    start = b"(()=>{\n'use strict';\n// Read-only original GPU contract."
    end = b'trialStops.push(["preview-config-v90",rpc.exports.stop]);\n})();'
    assert source.count(start) == source.count(end) == 1
    begin = source.index(start)
    finish = source.index(end, begin) + len(end)
    observer = source[begin:finish]
    assert b'"kind":"process","va"' not in observer
    assert observer.count(b'Interceptor.attach(') == 1
    for forbidden in (b'new NativeFunction', b'Interceptor.replace', b'.writePointer(', b'.writeByteArray('):
        assert forbidden not in observer
    candidate = source[:begin] + source[finish:]
    assert candidate[:begin] + observer + candidate[begin:] == source
    assert b'nezha28PreviewGpuContractObserver' not in candidate
    return candidate


if __name__ == '__main__':
    source = (EVIDENCE / 'native-device.js').read_bytes()
    candidate = without_gpu_diagnostic(source)
    assert hashlib.sha256(candidate).hexdigest() == '37fd79407c4605b0834fa8c81d0fd61b411108c2791583ca43f2d1ed0e1bf91d'
    output = EVIDENCE / 'native-no-gpu-diagnostic.js'
    output.write_bytes(candidate)
    subprocess.run(['node', '--check', str(output)], check=True)
    print(hashlib.sha256(candidate).hexdigest(), len(candidate), 'removed bytes', len(source)-len(candidate))
