#!/usr/bin/env python3
"""Run the actual service controller with a fake clock and Android commands."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


def stub(command, args):
    root = Path(os.environ['RECOVERY_FIXTURE'])
    state_path = root / 'fixture.json'
    state = json.loads(state_path.read_text())
    runtime = root / 'runtime'
    status = (runtime / 'status').read_text().strip() if (runtime / 'status').exists() else ''
    result, output = 0, ''
    scenario = state['scenario']
    state['events'].append([command, args, state['pid']])
    if command == 'pidof':
        if state.pop('vanish', False):
            result = 1
        else:
            output = str(state['pid'])
    elif command == 'setprop':
        state['props'].append(args)
        if args == ['ctl.stop', 'cameraserver'] and scenario == 'vanish' and not state.get('vanished'):
            state['vanish'] = state['vanished'] = True
        if args == ['ctl.stop', 'cameraserver'] and scenario == 'stop-fails' and not state.get('stop_failed'):
            state['stop_failed'] = True
            result = 1
        if args == ['ctl.restart', 'vendor.camera-provider']:
            state['restarts'] += 1
            manual = state.pop('request_pending', False)
            old_pid = state['pid']
            if scenario == 'cooldown' and status.startswith('degraded:'):
                state['recovered'] = True
                state['cooldown_retry_at'] = state['elapsed']
            if scenario == 'restart-fails' or (manual and scenario == 'request-fails'):
                result = 1
            elif manual and scenario == 'request-delayed':
                state['pending_pid'] = old_pid + 1
                state['pid_wait_steps'] = 0
            else:
                state['pid'] += 1
            if manual:
                state['manual_restart'] = [old_pid, state.get('pending_pid', state['pid']), result]
    elif command == 'session':
        state['attempts'].append(args[0])
        try:
            os.fstat(9)
            state['session_fd9'] = True
        except OSError:
            pass
        if scenario in ('degraded', 'request', 'request-delayed', 'request-fails', 'newpid', 'restart-fails', 'cooldown') and not state.get('recovered'):
            result = 1
        if scenario == 'changed' and len(state['attempts']) == 1:
            state['pid'] += 1
    elif command == 'date':
        output = str(1000 + state['elapsed']) if args == ['+%s'] else 'fixture-time'
    elif command == 'cut':
        assert args == ['-d.', '-f1', '/proc/uptime'], args
        output = str(1000 + state['elapsed'])
    elif command == 'sleep':
        state['steps'] += 1
        state['elapsed'] += int(args[0])
        state['statuses'].append(status)
        if 'pending_pid' in state:
            state['pid_wait_steps'] += 1
            if state['pid_wait_steps'] >= 2:
                state['pid'] = state.pop('pending_pid')
        if status.startswith('degraded:'):
            state['degraded_steps'] += 1
            if state['degraded_steps'] == 3:
                if scenario in ('request', 'request-delayed', 'request-fails'):
                    (runtime / 'recover-request').touch()
                    state['request_pending'] = True
                    state['recovered'] = True
                elif scenario == 'newpid':
                    state['pid'] += 1
                elif scenario != 'cooldown':
                    (root / 'module' / 'disable').touch()
            if scenario == 'newpid' and state['degraded_steps'] == 6:
                assert len(state['attempts']) == 3, 'New PID bypassed exhausted budget'
                (runtime / 'recover-request').touch()
                state['request_pending'] = True
                state['recovered'] = True
            if scenario == 'request-fails' and state.get('manual_restart') and state['degraded_steps'] >= 6:
                (root / 'module' / 'disable').touch()
        if status.startswith('ready:'):
            if scenario == 'rapid':
                state['pid'] += 1
            elif scenario == 'stable' and len(state['attempts']) == 1:
                if state['elapsed'] >= 65:
                    state['pid'] += 1
            elif scenario == 'stable' and len(state['attempts']) < 4:
                state['pid'] += 1
            else:
                (root / 'module' / 'disable').touch()
        if state['steps'] > 100:
            (root / 'module' / 'disable').touch()
    state_path.write_text(json.dumps(state))
    if output:
        print(output)
    return result


def check(scenario, loop):
    with tempfile.TemporaryDirectory(prefix='leica-recovery-') as directory:
        root = Path(directory)
        module = root / 'module'
        runtime = root / 'runtime'
        module.mkdir()
        runtime.mkdir()
        script = str(Path(__file__).resolve())
        invoke = shlex.quote(sys.executable) + ' ' + shlex.quote(script) + ' --stub '
        for name in ('session', 'diagnostics'):
            (module / (name + '.sh')).write_text('#!/bin/sh\nexec ' + invoke + name + ' "$@"\n')
        state = dict(scenario=scenario, pid=200, steps=0, elapsed=0, attempts=[],
                     props=[], events=[], restarts=0, statuses=[], degraded_steps=0, session_fd9=False)
        (root / 'fixture.json').write_text(json.dumps(state))
        preamble = ('set -eu\nMODDIR=' + shlex.quote(str(module)) + '\n'
                    'RUNDIR=' + shlex.quote(str(runtime)) + '\nPROFILE_DIR=$MODDIR\n'
                    'exec 9> "$RUNDIR/service.lock"\nstate_check(){ return 0; }\n')
        preamble += "dumpsys(){ printf 'Active Camera Clients:\\n[]\\nAllowed user IDs: 0\\n'; }\n"
        for name in ('pidof', 'setprop', 'sleep', 'date', 'am', 'cut'):
            preamble += name + '(){ ' + invoke + name + ' "$@"; }\n'
        controller = root / 'controller.sh'
        # Keep the real controller; only substitute Android's shell executable.
        controller.write_text(preamble + loop.replace('/system/bin/sh', '/bin/sh').replace('/system/bin/dumpsys','dumpsys'))
        env = dict(os.environ, RECOVERY_FIXTURE=str(root))
        run = subprocess.run(['/bin/sh', str(controller)], env=env, capture_output=True,
                             text=True, timeout=60)
        state = json.loads((root / 'fixture.json').read_text())
        detail = scenario + ': ' + json.dumps(state) + '\n' + run.stdout + run.stderr
        assert run.returncode == 0, detail
        assert (module / 'disable').exists(), 'Controller exited before fixture termination: ' + detail
        assert state['steps'] <= 100, 'Controller never reached expected state: ' + detail
        assert not state['session_fd9'], 'Session inherited the controller lock: ' + detail
        if scenario == 'cooldown':
            assert state['cooldown_retry_at'] >= 120 and state['attempts'] == ['200','201','202','204'], detail
            assert any(s.startswith('ready:') for s in state['statuses']), detail
        elif scenario == 'vanish':
            assert state.get('vanished') and state['attempts'] == ['200'], detail
        elif scenario in ('degraded', 'request', 'request-delayed', 'request-fails', 'newpid', 'restart-fails'):
            assert state['degraded_steps'] >= 3, detail
            assert state['attempts'][:3] == (['200'] * 3 if scenario == 'restart-fails' else ['200', '201', '202']), detail
            if scenario in ('degraded', 'restart-fails'):
                assert len(state['attempts']) == 3 and state['restarts'] <= 3, detail
            elif scenario == 'request-fails':
                assert len(state['attempts']) == 3 and state['manual_restart'] == [203, 203, 1], detail
                assert not any(s.startswith('ready:') for s in state['statuses']), detail
                assert any(s.startswith('degraded:provider-restart:') for s in state['statuses']), detail
                assert not (runtime / 'recover-request').exists(), detail
            else:
                assert len(state['attempts']) == 4, detail
                old_pid, new_pid, result = state['manual_restart']
                assert result == 0 and new_pid == old_pid + 1, detail
                assert state['attempts'][-1] == str(new_pid) and str(old_pid) not in state['attempts'][3:], detail
                restart_index = next(i for i, e in enumerate(state['events']) if e == ['setprop', ['ctl.restart', 'vendor.camera-provider'], old_pid])
                session_index = next(i for i, e in enumerate(state['events']) if e[0] == 'session' and e[1][0] == str(new_pid))
                assert restart_index < session_index, detail
                if scenario == 'request-delayed':
                    assert state['pid_wait_steps'] >= 2, detail
                assert any(s.startswith('ready:') for s in state['statuses']), detail
                assert not (runtime / 'recover-request').exists(), detail
        elif scenario == 'changed':
            assert state['attempts'][:2] == ['200', '202'], detail
            assert not any(s.startswith('ready:200:') for s in state['statuses']), detail
        elif scenario == 'rapid':
            assert state['degraded_steps'] >= 3 and len(state['attempts']) == 3, detail
            assert state['restarts'] <= 3, detail
        elif scenario == 'stop-fails':
            assert state.get('stop_failed') and state['attempts'] == ['200'], detail
        elif scenario == 'stable':
            assert state['attempts'] == ['200', '201', '202', '203'] and state['degraded_steps'] == 0, detail
        print('PASS:', scenario, flush=True)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--stub':
        sys.exit(stub(sys.argv[2], sys.argv[3:]))
    source = Path(__file__).with_name('ksu_service.sh').read_text()
    loop = source[source.index('\nlast=') + 1:]
    for scenario in ('vanish', 'degraded', 'request', 'request-delayed', 'request-fails', 'newpid', 'changed', 'rapid',
                     'stop-fails', 'restart-fails', 'stable', 'cooldown'):
        check(scenario, loop)
