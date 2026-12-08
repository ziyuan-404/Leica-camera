#!/usr/bin/env python3
"""Reuse the proven Create/CHI/cache initialization; freeze bounded real-frame probe."""
from pathlib import Path
import re
import json
import hashlib
import subprocess
from check_real_cct_videoexif import ROOT, SPECS
from check_legend_preview_original import elf

HERE=Path(__file__).resolve().parent
OUT=ROOT/'evidence/leica-moment-nezha28/resume-20261009'
OUT.mkdir(exist_ok=True)
old=(ROOT/'evidence/leica-moment-nezha28/resume-20261008/official-awb-load/original-awb-wrapper-create-trial.js').read_text()
prefix,body=old.split('rpc.exports={load(){',1)
init=body.split(' awbWrapperHooks.push(Interceptor.attach(privateFactoryGuard(awbWrapperTarget',1)[0]
assert init.endswith(' }}));\n')
# Private root fitting original storage keeps original formatter, file format and warm-start logic.
init=init[:init.index(' const cache=')]+"\n const cacheRoot=awbWrapperCore.base.add(0x36a306);\n if(cacheRoot.readUtf8String()!=='/data/vendor/camera')throw Error('Original warm root');\n if(!Memory.protect(cacheRoot,20,'rw-'))throw Error('Private warm root writable');\n cacheRoot.writeUtf8String('/data/vendor/lcawb');\n if(!Memory.protect(cacheRoot,20,'r--'))throw Error('Private warm root readonly');\n"

trial=(HERE/'original_awb_frames_trial.js').read_text()
_,_,_,_,read=elf(ROOT/SPECS['source_awb_wrapper']['path'])
# Source iterates requested outputs with stride24/type+16 and writes gains12/CCT4.
for va,head in [(0xd324,'17038052'),(0xd36c,'8923179b2a1140b95f150071ed0100545f2500714c040054'),
                (0xd8b8,'310140f9710600b4280200fd8f018052290a00bd11038052220340f91f2003d5950b119baf0e00b928000014'),
                (0xd950,'290140f91f2003d58823179bf63b40b991008052360100b9110d00b97afeff17')]:
    assert read(va,len(head)//2).hex()==head
for owner,va,head in re.findall(r"awbWrapperNative\(awbWrapper(Core|Source),(0x[0-9a-f]+),'([0-9a-f]+)'",trial):
    _,_,_,_,read=elf(ROOT/SPECS['source_awb_core' if owner=='Core' else 'source_awb_wrapper']['path'])
    assert read(int(va,16),len(head)//2).hex()==head
_,_,_,relocs,core_read=elf(ROOT/SPECS['source_awb_core']['path'])
for got,name,va,head in [
    (0x3feae0,'_ZN9MiAwbAlgo17CalLegendModeGainER14MiAWBAlgoGains',0x1351ec,'ffc301d1eb2b026de923036df52300f9'),
    (0x402900,'_ZN19CAWBCoreDataManager15SetIsLegendModeEb',0x20dd64,'280000124929835208682938c0035fd6')]:
    assert relocs[got]==dict(type=1026,symbol=name,value=va,addend=0)
    assert core_read(va,16).hex()==head
code=prefix+'function frameInitialize(){'+init+'}\n'+trial
path=OUT/'original-awb-frames-trial.js';path.write_text(code)
subprocess.run(['node','--check',str(path)],check=True)
subprocess.run(['node',str(HERE/'check_awb_frames_trial.js')],check=True)
# The public row ABI matches the actual captured Create/Set/Process contract.
assert 'rows.add(16).writeU32(1)' in trial and 'rows.add(40).writeU32(2)' in trial
assert 'module===256?1:0' in trial and 'id.request!==o.ready.request' in trial
assert 'frameProcess(o.source,this.inputs,list)' in trial
assert 'this.targetOutputs.write' not in trial
report=dict(sha256=hashlib.sha256(code.encode()).hexdigest(),sourceInitReused=True,
            outputBuffersPrivate=True,privateWarmCache='/data/vendor/lcawb',maxFramesPerCamera=60,phoneVerified=False)
(OUT/'original-awb-frames-trial.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
