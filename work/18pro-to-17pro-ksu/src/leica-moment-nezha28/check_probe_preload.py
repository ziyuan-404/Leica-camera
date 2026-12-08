"""Exercise both attach-only runners without starting a server or touching a phone."""
import ast
import shlex
from pathlib import Path
from types import SimpleNamespace

source = Path(__file__).resolve().parent
for path in (source.parent / 'gallery-v2-research/run_provider_probe.py',
             source / 'run_independent_app_probe.py'):
    tree = ast.parse(path.read_text())
    run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'run')
    loop = next(node for node in ast.walk(run) if isinstance(node, ast.For)
                and isinstance(node.iter, ast.List) and len(node.iter.elts) == 2
                and any(isinstance(n, ast.Name) and n.id == 'device_port' for n in ast.walk(node.target)))
    assignments = [node for node in loop.body if isinstance(node, ast.Assign)]
    for spawn in (False, True) if 'independent' in path.name else (False,):
        commands = []
        namespace = dict(args=SimpleNamespace(spawn=spawn, base_port=38744), device_port=38744,
                         SERVER='/verified/server', shim='/verified/shim',
                         root=lambda command: commands.append(command) or '123')
        # Stop after the PID assignment; never execute the following adb forward.
        for node in assignments:
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), namespace)
            if any(isinstance(n, ast.Name) and n.id == 'pid' for n in ast.walk(node.targets[0])):
                break
        assert len(commands) == 1
        assert ('--disable-preload' in commands[0]) == (not spawn)
        assert '--listen=127.0.0.1:38744' in commands[0]
    if 'independent' not in path.name:
        commands=[]
        namespace.update(args=SimpleNamespace(base_port=38744,socket_shim='/verified/label.so'),
                         shlex=shlex,root=lambda command:commands.append(command) or '123')
        for node in assignments:
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), namespace)
            if any(isinstance(n, ast.Name) and n.id == 'pid' for n in ast.walk(node.targets[0])):
                break
        assert commands[0].startswith('LD_PRELOAD=/verified/label.so /verified/server --disable-preload ')
print('PASS: provider/app attach disables preload; explicit spawn preserves its existing path')
