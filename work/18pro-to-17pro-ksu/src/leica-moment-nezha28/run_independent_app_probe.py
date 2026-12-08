#!/usr/bin/env python3
"""Run a bounded native provider probe without patching SELinux policy."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import threading
import time
import frida
import socket
import struct

ADB = ['adb', '-s', '16a133e']
SERVER = '/data/local/tmp/18pro17pro-original-apps/frida-server-17.22.2-android-arm64-no-selinux-debug'
SERVER_SHA = '4849f595c79dd2e81e026b4a05dd4b282da77ea262eff4812fb734e87fedd91f'


def root(command):
    return subprocess.check_output(ADB + ['shell', 'su -c ' + shlex.quote(command)], text=True, timeout=20).strip()


def start_time(stat):
    # comm can contain spaces, including Frida shutdown thread names.
    return stat.rsplit(')', 1)[1].split()[19]


def stop_server(owner):
    pid = owner['pid']
    if not root(f'if [ -d /proc/{pid} ]; then echo yes; fi'):
        return
    assert start_time(root(f'cat /proc/{pid}/stat')) == owner['starttime']
    assert root(f'readlink /proc/{pid}/exe') == SERVER
    root(f'kill -TERM {pid}')
    for _ in range(30):
        if not root(f'if [ -d /proc/{pid} ]; then echo yes; fi'):
            return
        time.sleep(.2)
    raise RuntimeError('Owned debug server did not exit')


def run(args):
    assert args.app and not args.restart_provider, 'Independent App only; provider mutations forbidden'
    assert 'globalThis.isolatedFactoryRpc.arm()' not in args.script.read_text() or args.load, 'Isolated factory requires --load before Camera startup'
    out = args.output.resolve()
    out.mkdir()
    state = {'servers': [], 'policy_before': root('sha256sum /sys/fs/selinux/policy').split()[0]}
    assert root('getenforce') == 'Enforcing'
    assert root('sha256sum ' + SERVER).split()[0] == SERVER_SHA
    shim = '/data/local/tmp/18pro17pro-original-apps/libzymbiote_socket_shim.so'
    if args.spawn:
        assert root('sha256sum ' + shim).split()[0] == 'ca66b952e80997d3f5fd439c09562db4099ef262a221b5ff07f374d01443318e'
    assert root('sha256sum /odm/lib64/libmicamera_adapter.so').split()[0] == args.adapter_sha
    if args.script.name == 'mia_filmnoise_factory.js':
        for name, expected in [('com.xiaomi.plugin.filmnoise.so', '4481151c7cab182a3ca38d4201a247b30585aaf715ded1a70729c61359159a38'),
                               ('libmialgo_monopan.so', '85b77b7af14b7748048cb8218cf1013d9a16b8550ebf67e5b34ca0751f29678f')]:
            assert root('sha256sum /data/vendor/camera/18pro17pro-m3-trial/' + name).split()[0] == expected
    provider = int(root('pidof vendor.qti.camera.provider-service_64'))
    provider_start = start_time(root(f'cat /proc/{provider}/stat'))
    target = int(root('pidof com.kobbin.leicacamera')) if args.app and not args.spawn else provider
    state['provider_pid'] = provider
    sessions, forwards = [], []
    agent = None
    timer = None
    debugger = None
    try:
        for device_port in [args.base_port, args.base_port + 1]:
            env = f'FRIDA_ZYMBIOTE_SHIM_ENABLE=1 LD_PRELOAD={shim} ' if args.spawn and device_port == args.base_port else ''
            preload = '' if args.spawn else ' --disable-preload'
            pid = int(root(f'{env}{SERVER}{preload} --listen=127.0.0.1:{device_port} > /data/local/tmp/18pro17pro-original-apps/probe-{device_port}.log 2>&1 < /dev/null & echo $!'))
            state['servers'].append({'pid': pid, 'starttime': start_time(root(f'cat /proc/{pid}/stat'))})
            local = subprocess.check_output(ADB + ['forward', 'tcp:0', f'tcp:{device_port}'], text=True).strip()
            forwards.append(local)
        manager = frida.get_device_manager()
        first, second = [manager.add_remote_device('127.0.0.1:' + port) for port in forwards]
        cancel = frida.Cancellable()
        timer = threading.Timer(60 if args.spawn else 20, cancel.cancel)
        timer.start()
        with cancel:
            # Prime only the first owned server's agent, by attaching to our second server.
            prime = first.attach(state['servers'][1]['pid'])
            sessions.append(prime)
            js = prime.create_script('send({event:"owned-prime",pid:Process.id});')
            js.load(); js.unload(); prime.detach(); sessions.remove(prime)
            pid = state['servers'][0]['pid']
            listing = root(f'ls -l /proc/{pid}/fd')
            descriptors = [int(re.search(r'\s(\d+) ->', line)[1]) for line in listing.splitlines()
                           if ' /memfd:frida-agent-64.so (deleted)' in line]
            assert len(descriptors) == 1, descriptors
            fd = descriptors[0]
            agent = f'/proc/{pid}/fd/{fd}'
            state['agent'] = agent
            state['agent_identity'] = root('stat -Lc "%i %s" ' + agent)
            assert state['agent_identity'].split()[1] == '24950448'
            assert root('stat -Lc %C ' + agent) == 'u:object_r:tmpfs:s0'
            fix = second.attach(pid); sessions.append(fix)
            patch = fix.create_script(f'''
const fd={fd};
const open=new SystemFunction(Module.getGlobalExportByName('open'),'int',['pointer','int']);
const dup3=new SystemFunction(Module.getGlobalExportByName('dup3'),'int',['int','int','int']);
const close=new NativeFunction(Module.getGlobalExportByName('close'),'int',['int']);
rpc.exports={{apply(){{const copy=open(Memory.allocUtf8String('/proc/self/fd/'+fd),0x80000);
if(copy.value<0)throw new Error('open '+copy.errno);
const result=dup3(copy.value,fd,0x80000);close(copy.value);
if(result.value!==fd)throw new Error('dup3 '+result.errno);return result.value;}}}};
''')
            patch.load(); assert patch.exports_sync.apply() == fd
            patch.unload(); fix.detach(); sessions.remove(fix)
            flags = int(re.search(r'flags:\s+(\d+)', root(f'cat /proc/{pid}/fdinfo/{fd}'))[1], 8)
            assert flags & 3 == 0
            app_context = root('ls -Zd /data/user/0/com.kobbin.leicacamera').split()[0]
            assert app_context.startswith('u:object_r:app_data_file:s0:'), app_context
            root('chcon u:object_r:appdomain_tmpfs:s0:' + app_context.split(':s0:', 1)[1] + ' ' + agent)
            if args.spawn:
                # spawn performs its own force-stop immediately before launch.
                # An earlier stop races HyperOS FastRestart during agent priming.
                previous = root('pidof com.kobbin.leicacamera || true')
                previous_start = start_time(root(f'cat /proc/{previous}/stat')) if previous else None
                target = first.spawn('com.kobbin.leicacamera')
                current_start = start_time(root(f'cat /proc/{target}/stat'))
                assert str(target) != previous or current_start != previous_start, 'Warm App rejected'
                state['cold_spawn'] = dict(previous_pid=previous, previous_start=previous_start,
                                           pid=target, start=current_start)
            context = root(f'cat /proc/{target}/attr/current').rstrip('\0')
            assert context.startswith('u:r:untrusted_app') and ':s0:' in context, context
            categories = context.split(':s0:', 1)[1]
            root('chcon u:object_r:appdomain_tmpfs:s0:' + categories + ' ' + agent)
            state['target_context'] = context
            state['target_pid'] = target
            session = first.attach(target); sessions.append(session)
            source = args.script.read_text()
            (out / 'probe.js').write_text(source)
            state['script_sha256'] = hashlib.sha256(source.encode()).hexdigest()
            if args.app:
                from frida_tools import application
                bridge = Path(application.__file__).parent / 'bridges/java.js'
                source = bridge.read_text() + '\nglobalThis.Java=bridge;\n' + source
            script = session.create_script(source)
            detached = []
            session.on('detached', lambda reason, crash: detached.append(dict(reason=reason, crash=str(crash))))
            script_errors = []
            def receive(item, data):
                if item.get('type') == 'error':
                    script_errors.append(item)
                assert data is None, 'This read-only runner does not accept image payloads'
                with (out / 'messages.jsonl').open('a') as file:
                    file.write(json.dumps(item) + '\n')
                rendered = json.dumps(item)
                print(rendered if len(rendered) < 4000 else json.dumps({'event': item.get('payload', {}).get('event'), 'recorded_chars': len(rendered)}), flush=True)
            script.on('message', receive)
            script.load()
            assert not script_errors, script_errors
            if args.resume_debug:
                assert not args.spawn
                port = subprocess.check_output(ADB + ['forward', 'tcp:0', f'jdwp:{target}'], text=True).strip()
                forwards.append(port)
                debugger = socket.create_connection(('127.0.0.1', int(port)), timeout=10)
                debugger.sendall(b'JDWP-Handshake')
                handshake = b''
                while len(handshake) < 14:
                    part = debugger.recv(14-len(handshake))
                    assert part, 'JDWP closed before handshake'
                    handshake += part
                assert handshake == b'JDWP-Handshake'
                debugger.sendall(struct.pack('>IIBBB', 11, 1, 0, 1, 9))
                state['debugger_resumed_pid'] = target
            if args.spawn:
                first.resume(target)
            if args.load:
                state['load_result'] = script.exports_sync.load()
        timer.cancel()
        deadline = time.monotonic() + args.seconds
        capture_at = time.monotonic() + min(3, args.seconds / 2)
        captured = False
        while time.monotonic() < deadline:
            assert not script_errors, script_errors
            assert not detached, detached
            if not captured and time.monotonic() >= capture_at:
                subprocess.run(ADB + ['shell', 'screencap', '-d', '4630946949513469331', '-p', '/data/local/tmp/leica-bounded-preview.png'], check=True, timeout=5)
                subprocess.run(ADB + ['pull', '/data/local/tmp/leica-bounded-preview.png', str(out / 'screen.png')], check=True, timeout=5, capture_output=True)
                captured = True
            if args.stop_file and args.stop_file.exists():
                break
            if args.mode_file and args.mode_file.exists():
                mode = int(args.mode_file.read_text().strip())
                args.mode_file.unlink()
                result = script.exports_sync.selectmode(mode)
                state.setdefault('mode_selections', []).append(result)
                print(json.dumps(result), flush=True)
            time.sleep(min(.25, max(0, deadline - time.monotonic())))
        if args.retain:
            script.eternalize()
            state['retained'] = True
            state['result'] = {'scriptEternalized': True, 'until': 'target process exit', 'stopNotCalled': True}
        else:
            state['result'] = script.exports_sync.stop()
            if not args.restart_provider:
                script.unload()
    finally:
        if debugger:
            debugger.close()
        if args.resume_debug:
            root('am clear-debug-app')
        if timer:
            timer.cancel()
        errors = []
        if not state.get('retained'):
            root('am force-stop com.kobbin.leicacamera')
        if args.restart_provider and not state.get('retained'):
            try:
                if root('pidof vendor.qti.camera.provider-service_64') == str(provider):
                    assert start_time(root(f'cat /proc/{provider}/stat')) == provider_start
                    root('am force-stop com.kobbin.leicacamera')
                    root('setprop ctl.restart vendor.camera-provider')
                    for _ in range(50):
                        current = root('pidof vendor.qti.camera.provider-service_64 || true')
                        if current and current != str(provider):
                            break
                        time.sleep(.2)
                    else:
                        raise RuntimeError('Provider restart did not complete')
                state['provider_restarted_for_cleanup'] = True
            except Exception as error: errors.append(str(error))
        for session in reversed(sessions):
            try: session.detach()
            except Exception as error: errors.append(str(error))
        if agent:
            try:
                assert root('stat -Lc "%i %s" ' + agent) == state['agent_identity']
                root('chcon u:object_r:tmpfs:s0 ' + agent)
            except Exception as error: errors.append(str(error))
        for owner in reversed(state['servers']):
            try: stop_server(owner)
            except Exception as error: errors.append(str(error))
        for port in forwards:
            subprocess.run(ADB + ['forward', '--remove', 'tcp:' + port], check=True)
        state.update(cleanup_errors=errors, policy_after=root('sha256sum /sys/fs/selinux/policy').split()[0],
                     enforcing=root('getenforce'), provider_after=root('pidof vendor.qti.camera.provider-service_64'))
        (out / 'session.json').write_text(json.dumps(state, indent=2))
        assert not errors, errors
        assert state['policy_before'] == state['policy_after'] and state['enforcing'] == 'Enforcing'
        assert state['provider_after'] == str(provider) if state.get('retained') else (state['provider_after'] != str(provider) if args.restart_provider else state['provider_after'] == str(provider))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script', type=Path)
    parser.add_argument('output', type=Path)
    # A natural 600-second foreground DSAC delay needs a longer bounded probe.
    parser.add_argument('--seconds', type=int, default=2, choices=range(1, 1801))
    parser.add_argument('--adapter-sha', default='4194931e4a68da530a2256d4dfaf0344d1602aa814951b0d90b0707a18bb5544', choices=['4194931e4a68da530a2256d4dfaf0344d1602aa814951b0d90b0707a18bb5544', '1e923603fb4a94f300cf792122aab189bf143bbd34e47e6782a83ca332de6b18', '4126b0343458ffb7a4d4c2d34aaeb4e902ab6223d53ae03afcb10c1c66605a7f'])
    parser.add_argument('--retain', action='store_true', help='Eternalize successful script; failures still clean up/restart; no boot persistence')
    parser.add_argument('--spawn', action='store_true', help='Cold Camera launch through the exact existing owned socket shim')
    parser.add_argument('--resume-debug', action='store_true', help='Resume only the observed independent PID through its JDWP port')
    parser.add_argument('--app', action='store_true', help='Attach current Camera main process with bundled Java bridge')
    parser.add_argument('--stop-file', type=Path, help='Stop cleanly when this host file appears')
    parser.add_argument('--mode-file', type=Path, help='Consume an original App mode number through this same agent')
    parser.add_argument('--load', action='store_true', help='Call explicit native trial rpc.load after script initialization')
    parser.add_argument('--restart-provider', action='store_true', help='Restart the owned provider before detaching resident native trial code')
    parser.add_argument('--base-port', type=int, default=38744, choices=range(1024,65535))
    run(parser.parse_args())
