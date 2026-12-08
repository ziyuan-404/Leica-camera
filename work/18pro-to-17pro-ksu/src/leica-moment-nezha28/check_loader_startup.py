"""Check a real boot log: every loader succeeds, including asynchronous CHI readiness."""
import sys
import re
from pathlib import Path

text = re.split(r'(?m)^START ', Path(sys.argv[1]).read_text(errors='replace'))[-1]
assert 'READY ' in text, 'No completed provider session in this boot'
assert 'SESSION_FAILED' not in text, 'Boot contained a failed provider session'
blocks = text.split('LOADER_START ')[1:]
assert blocks, 'Loader lifecycle evidence missing'
for block in blocks:
    assert 'LEICA_LOADER_OK' in block, 'Loader did not complete: ' + block[:100]
gate = next(block for block in blocks if block.startswith('script=awb-ready.js '))
assert gate.index('phase=ready ') < gate.index('phase=eternalize'), 'Gate cleanup before readiness'
print('PASS: real boot completed every loader, including asynchronous CHI readiness')
