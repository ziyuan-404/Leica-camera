"""Exercise the delivery transform using the protected original build inputs."""
import ast
import json
from pathlib import Path
import re
import subprocess
import tempfile
from prepare_awb_startup import prepare

source = Path(__file__).resolve().parent
evidence = source.parents[1]/'evidence'
template = evidence/'leica-moment-nezha28/resume-20261010/ksu110/module'
row = next(r for r in json.loads((template/'source-scripts.json').read_text()) if r['name']=='awb-live')
tree = ast.parse((source/'build_ksu_package.py').read_text())
driver = next(ast.literal_eval(n.args[0].right).decode() for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr=='write_bytes'
              and len(n.args)==1 and isinstance(n.args[0], ast.BinOp)
              and isinstance(n.args[0].left, ast.Name) and n.args[0].left.id=='prefix_bytes')
common = Path(row['source']).read_text()+driver
inputs = [('common', common), ('pandora', common)]
for device in ('popsicle','pudding'):
    path = evidence/f'install-20261011/device-bundles/{device}/adapted/scripts-candidate/awb-live.js'
    inputs.append((device, path.read_text().replace('for(let i=0;i<80;i++)', 'for(let i=0;i<1200;i++)')))
for name, before in inputs:
    candidate = prepare(before)
    prefix = candidate.split("\nrecv('leica-start'", 1)[0]
    clean, inserted = re.subn(r" send\(\{event:'native-awb-stage',stage:'[^']+'\}\);\n", '', prefix)
    assert inserted == 11 and clean == before.rsplit('\n(async()=>{try{', 1)[0]
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder)/'awb-live.js'
        target.write_text(candidate)
        subprocess.run(['node', '--check', str(target)], check=True)
        subprocess.run(['node', str(source/'check_ksu_awb_ready.js'), str(target)], check=True)
    print('PASS: original native calls and ABI guards preserved:', name)
