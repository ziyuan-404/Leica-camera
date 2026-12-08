#!/usr/bin/env python3
"""Rebuild the bounded, non-routing AEC trial from checked native source."""
import json
import re
import subprocess
from pathlib import Path

H = Path(__file__).resolve().parent
O = H.parent.parent / 'evidence/leica-moment-nezha28/resume-20261009/original-aec'
template = (O / 'original-aec-shadow.js').read_text()
code = (H / 'original_aec_shadow.c').read_text()
template, count = re.subn(r'const aecShadowCode=.*?;\nconst aecShadowSpec=',
    lambda _: 'const aecShadowCode=' + json.dumps(code) + ';\nconst aecShadowSpec=', template, count=1)
assert count == 1
template = template.replace("let counter=null;", "let counter=null;let snapshot=null;let exposures=null;")
template = template.replace("counter=new NativeFunction(cm.counter,'uint',['uint','uint']);",
    "counter=new NativeFunction(cm.counter,'uint',['uint','uint']);snapshot=new NativeFunction(cm.snapshot,'uint',['uint','pointer','uint']);exposures=new NativeFunction(cm.exposures,'uint',['uint','pointer','uint']);")
template = template.replace('function stats(){', '''function controls(){
 const result=[];for(const camera of [0,2,3]){const p=Memory.alloc(3008),frame=snapshot(camera,p,3008);if(frame)result.push({camera,frame,source:privateFactoryHex(p,1512),target:privateFactoryHex(p.add(1512),1496)});const e=Memory.alloc(240),ef=exposures(camera,e,240);if(ef)result.push({camera,exposureFrame:ef,sourceExposure:privateFactoryHex(e,120),targetExposure:privateFactoryHex(e.add(120),120)});}return result;
}
function stats(){''')
template = template.replace("event:'aec-shadow-stats',stats:stats(),", "event:'aec-shadow-stats',stats:stats(),controls:controls(),")
template = template.replace('const result={stats:stats(),', 'const result={stats:stats(),controls:controls(),')
template = template.replace('busy&&i<100;', 'busy&&i<1000;')
template = template.replace('65536', '262144').replace('length:10', 'length:26')
template = template.replace('[7,24,25,29,30]', '[]').replace("partialOemOnly:true", "fixedOpticsOnly:true")
template = (H / 'original_aec_pool.js').read_text() + '\n' + (H / 'original_aec_ei.js').read_text() + '\n' + template
template = template.replace('cm=new CModule(aecShadowCode,imports);', 'Object.assign(imports,aecPoolImports(),aecEiImports());cm=new CModule(aecShadowCode,imports);')
template = template.replace(' Interceptor.flush();timer=', """ const producer=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','e5af556a7bfd9e1adea21efef7ac64df');
 hooks.push(Interceptor.attach(privateFactoryGuard(producer,{va:0x1438290,head:'3f2303d5eb2bb86de923016dfd7b02a9'}),{onEnter:cm.enter,onLeave:cm.hal_leave}));
 hooks.push(Interceptor.attach(privateFactoryGuard(producer,{va:0x158ada0,head:'3f2303d5ec0f17fceb2b016de923026d'}),{onEnter:cm.enter,onLeave:cm.ei_leave}));
 Interceptor.flush();timer=""")
keys = (H / 'observe_aec_tuning_keys.js').read_text()
combined = 'const aecApi=(()=>{\n' + template + '\nreturn rpc.exports;})();\n'
combined += 'const keysApi=(()=>{\n' + keys + '\nreturn rpc.exports;})();\n'
combined += "rpc.exports={load(){keysApi.load();try{return aecApi.load();}catch(error){keysApi.stop();throw error;}},async stop(){try{return {aec:await aecApi.stop()};}finally{send({event:'aec-key-selection',...keysApi.stop()});}}};\n"
dest = O / 'original-aec-controls-trial.js'
dest.write_text(combined)
subprocess.run(['node', '--check', str(dest)], check=True)
subprocess.run(['clang', '-DCHECK', '-Wall', '-Wextra', '-Werror', str(H / 'original_aec_shadow.c'), '-o', '/private/tmp/check_aec_shadow'], check=True)
subprocess.run(['/private/tmp/check_aec_shadow'], check=True)
print(dest)

# Validate the shared Set entry before either observer patches its prologue.
specs = json.loads(re.search(r'const aecShadowSpec=(.*);', template)[1])
prelude = template.split('const aecShadowCode=')[0]
nested = prelude + 'const nestedSpec=' + json.dumps(next(s for s in specs if s['kind'] == 'set')) + ';\n'
nested += (H / 'observe_aec_nested_trial.js').read_text()
trial = 'const aecNestedApi=(()=>{\n' + combined + '\nreturn rpc.exports;})();\n'
trial += 'const nestedApi=(()=>{\n' + nested + '\nreturn rpc.exports;})();\n'
trial += '''rpc.exports={async load(){nestedApi.prepare();let loaded=false;try{const result=await aecNestedApi.load();loaded=true;nestedApi.load();return result;}catch(error){try{if(loaded)await aecNestedApi.stop();}finally{nestedApi.stop();}throw error;}},async stop(){try{return {aec:await aecNestedApi.stop()};}finally{send({event:'aec-nested-final',...nestedApi.stop()});}}};
'''
nested_dest = O / 'original-aec-seg-trial.js'
nested_dest.write_text(trial)
subprocess.run(['node', '--check', str(nested_dest)], check=True)
print(nested_dest)
