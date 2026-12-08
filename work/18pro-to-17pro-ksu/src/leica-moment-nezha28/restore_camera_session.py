#!/usr/bin/env python3
"""Restore the already-tested session after provider exit; never reboot the phone.

Requires a fresh provider with no resident Leica hooks. Results are recorded by
the existing guarded runner. This is a host recovery tool, not boot persistence.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'evidence/leica-moment-nezha28'
RUNNER = BASE / 'resume-20261008/run_retained_provider_probe.py'
ADB = ['adb', '-s', '16a133e']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--native', type=Path, default=BASE / 'resume-20261009/gamma-raw-fix/native-static-capacity.js')
    parser.add_argument('--field', type=Path, default=BASE / 'resume-20261009/gamma-raw-fix/field-test-runtime.js')
    args = parser.parse_args()
    args.output.mkdir()
    subprocess.run(ADB + ['shell', 'am force-stop com.android.camera'], check=True)
    subprocess.run(ADB + ['shell', "su -c 'setprop ctl.stop cameraserver'"], check=True)
    # Stopping cameraserver can briefly restart its provider dependency.
    for _ in range(50):
        result = subprocess.run(ADB + ['shell', 'pidof vendor.qti.camera.provider-service_64'],
                                text=True, capture_output=True, check=False)
        pid = result.stdout.strip()
        if result.returncode == 0 and pid.isdigit():
            break
        time.sleep(.2)
    else:
        raise RuntimeError('Camera provider did not become available; no hooks loaded')
    raw = BASE / 'resume-20261009/system-nezha-99/raw-audit'
    steps = [('native', args.native), ('awb-loader', raw / 'awb-tof3-loader/probe.js'),
             ('awb-live', raw / 'awb-tof3-live/probe.js'),
             ('aec-loader', BASE / 'resume-20261009/original-aec/original-aec-load.js'),
             ('field', args.field),
             ('tele-awb', ROOT / 'src/leica-moment-nezha28/tele_awb_style_key_trial.js')]
    for i, (name, script) in enumerate(steps):
        if name == 'field':
            subprocess.run(ADB + ['shell', 'am force-stop com.android.camera'], check=True)
        out = args.output / name
        command = [sys.executable, str(RUNNER), str(script), str(out), '--load', '--retain',
                   '--seconds', '2', '--base-port', str(39204 + i * 10)]
        if name == 'awb-live':
            mode = args.output / 'awb-mode'
            mode.write_text('1')
            command += ['--mode-file', str(mode)]
        with (args.output / (name + '.log')).open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        result = json.loads((out / 'session.json').read_text())
        assert result['retained'] and not result['cleanup_errors']
        assert str(result['provider_pid']) == result['provider_after'] == pid
        print(name + ': restored in provider ' + pid, flush=True)
        if name == 'native':
            subprocess.run(ADB + ['shell', "su -c 'setprop ctl.start cameraserver'"], check=True)
            subprocess.run(ADB + ['shell', 'am start -W -a android.media.action.STILL_IMAGE_CAMERA'], check=True)
            time.sleep(3)
    print('Session restored; real capture verification remains required.', flush=True)


if __name__ == '__main__':
    main()
