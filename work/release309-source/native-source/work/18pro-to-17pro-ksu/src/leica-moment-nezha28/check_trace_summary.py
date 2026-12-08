"""Exercise the actual loader's JS logging shim with a simulated camera event."""
import ast
import re
import subprocess
from pathlib import Path

source = Path(__file__).with_name('ksu_loader.c').read_text()
block = source.split('static const char *trace_prefix =', 1)[1].split(';\nstatic void step', 1)[0]
shim = ''.join(ast.literal_eval(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', block))
test = '''
const assert=require('assert');let sent=[],logs=[];
Object.defineProperty(globalThis,'send',{value:v=>sent.push(v),writable:false,configurable:false});
global.Process={id:123,getModuleByName:()=>({getExportByName:()=>1})};
global.Memory={allocUtf8String:v=>v};
global.NativeFunction=function(){return (_,tag,s)=>logs.push(JSON.parse(s))};
const tracedSend=
''' + shim + ''';
for(let i=0;i<30;i++)tracedSend({event:'capture-test',mode:2,secret:'private',buffer:[1,2],error:'x'.repeat(300)});
assert.equal(sent.length,30);assert.equal(logs.length,24);
assert.equal(logs[0].mode,2);assert.equal(logs[0].error.length,200);
assert(!('secret' in logs[0]));assert(!('buffer' in logs[0]));
tracedSend({event:'legend-pruner-source-return',thread:321,before:{disabledNodes:0,throughPaths:2,disabledPorts:3,metadata:'private'},afterSource:{disabledNodes:5000,throughPaths:4,disabledPorts:5}});
assert.equal(logs[24].thread,321);assert.deepEqual(logs[24].before,{disabledNodes:0,throughPaths:2,disabledPorts:3});assert.deepEqual(logs[24].afterSource,{throughPaths:4,disabledPorts:5});
tracedSend({event:'native-awb-stats',stats:[{camera:0,values:[1,2,3],metadata:'private'},{camera:1,values:[3]},{camera:2,values:['secret']}]});
assert.deepEqual(logs[25].stats,[{camera:0,values:[1,2,3]}]);
tracedSend({event:'other',stats:[{camera:0,values:[1]}]});assert(!('stats' in logs[26]));
tracedSend({event:'aec-shadow-stats',stats:[{camera:0,values:[0,0,0]}]});assert.equal(logs.length,27);
tracedSend({event:'legend-snapshot-graph',type:0,flag68:0,before:'/odm/etc/camera/xiaomi/satsnapshot.json',after:'/odm/etc/camera/xiaomi/legendmonopansnapshot.json',metadata:{module:256,legend:2,signature:'/private/photo.jpg'}});
assert.deepEqual(logs[27],{event:'legend-snapshot-graph',pid:123,n:1,type:0,flag68:0,before:'satsnapshot.json',after:'legendmonopansnapshot.json',legend:2});
tracedSend({event:'legend-snapshot-graph',before:'/private/photo.jpg',after:'/odm/etc/camera/xiaomi/../secret.json',metadata:{module:163,legend:2}});
assert(!('before' in logs[28]));assert(!('after' in logs[28]));assert(!('legend' in logs[28]));
for(let i=0;i<30;i++)tracedSend({event:'dsac-policy-original-return',kind:'mask'});
tracedSend({event:'dsac-policy-original-return',kind:'storageDelay',delayReturnUnsigned:600000,policyBeforeRawU32:0,policyAfterRawU32:5,task:{address:'private'}});
assert.equal(logs.at(-1).kind,'storageDelay');assert.equal(logs.at(-1).n,1);assert.equal(logs.at(-1).delayReturnUnsigned,600000);assert(!('task' in logs.at(-1)));
tracedSend({event:'dsac-policy-original-return',kind:'algoDelay',originalBool:true,delayReturnUnsigned:-1});
assert.equal(logs.at(-1).originalBool,true);assert(!('delayReturnUnsigned' in logs.at(-1)));
console.log('PASS: event limits, original send and raw-field exclusion');
'''
subprocess.run(['node', '-e', test], check=True)
