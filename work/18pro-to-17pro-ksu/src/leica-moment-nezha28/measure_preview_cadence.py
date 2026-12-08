#!/usr/bin/env python3
"""Measure preview buffer readiness, not screen FPS (device present fence is stale).

Run with camera visible. Records a bounded 1x/.7x/5x/1x/5x/.7x sequence.
No recording or provider hooks; raw latency samples are retained for review.
"""
import argparse
import json
import re
import shlex
import statistics
import subprocess
import time
from pathlib import Path

ADB = ['adb', '-s', '16a133e', 'shell']


def shell(command):
    return subprocess.check_output(ADB + [command], text=True)


def summarize(rows):
    stamps = sorted({r[2] for r in rows if len(r) == 3 and 0 < r[2] < 2**63-1})
    intervals = [(b-a)/1e6 for a,b in zip(stamps, stamps[1:])]
    if not intervals:
        return {'frames': len(stamps)}
    ordered = sorted(intervals)
    return {'frames': len(stamps), 'buffer_ready_hz': 1000/statistics.mean(intervals),
            'median_ms': statistics.median(intervals), 'p95_ms': ordered[int((len(ordered)-1)*.95)],
            'max_ms': max(intervals), 'gaps_over_50ms': sum(v>50 for v in intervals),
            'gaps_over_100ms': sum(v>100 for v in intervals),
            'actual_present_timestamp_usable': len({r[1] for r in rows}) > 1}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--steady', action='store_true', help='Keep current lens; no taps')
    parser.add_argument('--seconds', type=float, default=3.5)
    args = parser.parse_args()
    args.output.mkdir()
    layers = shell('dumpsys SurfaceFlinger --list')
    matches = re.findall(r'RequestedLayerState\{([^\n{}]*SurfaceView\[com.android.camera/com.android.camera.Camera\]\(BLAST\)#[0-9]+)', layers)
    if len(matches) != 1:
        raise RuntimeError('Expected one camera preview layer: '+repr(matches))
    layer = matches[0]
    result = []
    sequence = [('steady',None)] if args.steady else [('1x',480),('.7x',330),('5x',740),('1x-return',480),('5x-return',740),('.7x-return',330)]
    for label, x in sequence:
        # Vendor --latency-clear retains old entries; establish an explicit cutoff.
        prior = shell('dumpsys SurfaceFlinger --latency '+shlex.quote(layer))
        prior_rows = [[int(v) for v in line.split()] for line in prior.splitlines() if re.fullmatch(r'\d+\s+\d+\s+\d+',line)]
        cutoff = max((r[2] for r in prior_rows if 0 < r[2] < 2**63-1), default=0)
        if x is not None:
            shell(f'input tap {x} 1840')
        rows = []; raw = []
        # Repeated dumpsys calls perturb the preview. Read once after the interval.
        time.sleep(args.seconds)
        sample = shell('dumpsys SurfaceFlinger --latency '+shlex.quote(layer))
        raw.append(sample)
        for line in sample.splitlines():
            if re.fullmatch(r'\d+\s+\d+\s+\d+',line):
                row = [int(v) for v in line.split()]
                if row[2] > cutoff:
                    rows.append(row)
        (args.output/(label+'.txt')).write_text('\n'.join(raw))
        stamps = sorted({r[2] for r in rows if 0 < r[2] < 2**63-1})
        record = {'lens': label, 'cutoff_ns':cutoff, **summarize(rows)}
        record['gaps'] = [{'after_s':(a-cutoff)/1e9,'ms':(b-a)/1e6} for a,b in zip(stamps,stamps[1:]) if b-a>50_000_000]
        record['after_two_seconds'] = summarize([r for r in rows if r[2]>cutoff+2_000_000_000])
        result.append(record)
        print(json.dumps(record), flush=True)
    (args.output/'summary.json').write_text(json.dumps({'layer':layer,'metric':'buffer readiness; not actual screen presentation','runs':result},indent=2))


if __name__ == '__main__':
    assert summarize([[1,7,1_000_000_000],[2,7,1_033_000_000],[2,7,1_033_000_000]])['median_ms'] == 33
    assert not summarize([[1,7,1],[2,7,2]])['actual_present_timestamp_usable']
    assert summarize([]) == {'frames':0}
    main()
