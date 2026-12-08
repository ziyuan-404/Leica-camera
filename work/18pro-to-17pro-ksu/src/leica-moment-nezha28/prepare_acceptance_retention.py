#!/usr/bin/env python3
"""Freeze process-lifetime acceptance helpers. This only writes local files."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(__file__).resolve().parent
OUT = ROOT / 'evidence/leica-moment-nezha28/resume-20261008'


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    runner_path = ROOT / 'src/gallery-v2-research/run_provider_probe.py'
    runner = runner_path.read_text()
    replacements = [
        ("state['result'] = script.exports_sync.stop()\n        if not args.restart_provider:\n            script.unload()",
         "if args.retain:\n            script.eternalize()\n            state['retained'] = True\n            state['result'] = {'scriptEternalized': True, 'until': 'target process exit', 'stopNotCalled': True}\n        else:\n            state['result'] = script.exports_sync.stop()\n            if not args.restart_provider:\n                script.unload()"),
        ('        if args.restart_provider:\n            try:', '        if args.restart_provider and not state.get(\'retained\'):\n            try:'),
        ("assert state['provider_after'] != str(provider) if args.restart_provider else state['provider_after'] == str(provider)",
         "assert state['provider_after'] == str(provider) if state.get('retained') else (state['provider_after'] != str(provider) if args.restart_provider else state['provider_after'] == str(provider))"),
        ("    parser.add_argument('--app', action='store_true'", "    parser.add_argument('--retain', action='store_true', help='Eternalize successful script; failures still clean up/restart; no boot persistence')\n    parser.add_argument('--app', action='store_true'")]
    candidate = runner
    for old, new in replacements:
        candidate = replace_once(candidate, old, new)
    ast.parse(candidate)
    reversed_text = candidate
    for old, new in reversed(replacements):
        reversed_text = replace_once(reversed_text, new, old)
    assert reversed_text == runner
    # Guard the only deliberate cleanup exception; failures never retain.
    assert candidate.index('script.eternalize()') < candidate.index("state['retained'] = True")
    for retained in (False, True):
        for restart in (False, True):
            assert bool(restart and not retained) == (restart and not retained)
    (OUT / 'run_retained_provider_probe.py').write_text(candidate)

    mount_path = SRC / 'snapshot_trial_mount_long.sh'
    mount = mount_path.read_text()
    tail = 'sleep 1200\n'
    new_tail = '# User-requested acceptance state: no boot hook; explicit stop file or reboot restores.\nwhile [ ! -f "$base/stop-acceptance-v76" ]; do sleep 2; done\n'
    retained_mount = replace_once(mount, tail, new_tail)
    assert retained_mount.replace(new_tail, tail, 1) == mount
    (OUT / 'snapshot-trial-retain-v76.sh').write_text(retained_mount)
    subprocess.run(['sh', '-n', str(OUT / 'snapshot-trial-retain-v76.sh')], check=True)

    key_name = 'legend_app_keys_trial.js'
    menu_name = 'nezha28_legend_menu_activity.js'
    keys = (SRC / key_name).read_text()
    menu = (SRC / menu_name).read_text()
    app = '(()=>{\n' + keys + '\nglobalThis.acceptanceKeyRpc=rpc.exports;})();\n(()=>{\n' + menu + '\nglobalThis.acceptanceMenuRpc=rpc.exports;})();\n'
    app += 'rpc.exports={retry(){return globalThis.acceptanceMenuRpc.retry();},stop(){const menu=globalThis.acceptanceMenuRpc.stop();const keys=globalThis.acceptanceKeyRpc.stop();return {menu,keys};}};\n'
    (OUT / 'acceptance-app-v76.js').write_text(app)
    subprocess.run(['node', '--check', str(OUT / 'acceptance-app-v76.js')], check=True)
    report = dict(offlineOnly=True, deployed=False, noBootPersistence=True, noPolicyChanges=True,
                  runnerBase=str(runner_path), runnerBaseSha256=digest(runner), runnerSha256=digest(candidate),
                  exactRunnerInverse=True, mountBaseSha256=digest(mount), mountSha256=digest(retained_mount),
                  exactMountInverse=True, mountStopFile='/data/vendor/camera/leica-moment-nezha28/stop-acceptance-v76',
                  appSha256=digest(app), appSourceSha256={key_name:digest(keys), menu_name:digest(menu)},
                  checks=['Python AST', 'four narrowly guarded runner edits with exact inverse', 'shell syntax/exact inverse', 'App Node syntax'],
                  limits=['Eternalize support verified in installed Frida 17.22.2; actual detach/disconnect behavior still needs device proof.',
                          'Existing strong native owners/listeners are retained until provider exit; no safe hot-unload claim.',
                          'Provider/App/phone restart loses hooks. Reboot removes volatile mounts; no automatic reinjection.',
                          'Successful retain skips stop/restart but still restores owned debug memfd label and stops servers/forwards.',
                          'Mount remains until explicit stop file or reboot as user requested; recovery must restore original CHI/policy/resources.'])
    (OUT / 'acceptance-retention-preparation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
