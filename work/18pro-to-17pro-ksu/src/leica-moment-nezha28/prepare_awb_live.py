#!/usr/bin/env python3
from pathlib import Path
import json,subprocess,hashlib
H=Path(__file__).resolve().parent
O=H.parent.parent/'evidence/leica-moment-nezha28/resume-20261009'
base=(O/'original-awb-frames-trial.js').read_text().split("'use strict';\n// Bounded shadow execution.")[0]
base=base.replace("cacheRoot.readUtf8String()!=='/data/vendor/camera'","!['/data/vendor/camera','/data/vendor/lcawb'].includes(cacheRoot.readUtf8String())")
from check_awb_oem_abi import main as check_oem
check_oem()
c=(H/'original_awb_live.c').read_text()
extra=dict(powerId='cc4ccaf8aef93b678908ef997b876186',poolId='2ea86aa4aebfdebf2d4aea7169843212',cppIds=['ada37e5198285720b02f7d77fd27626c7782fe29','3c55e736843ec0ef5373038263fc7da706a01eba'])
js=base+'\nconst liveExtraSpec='+json.dumps(extra)+';\nconst liveCode='+json.dumps(c)+';\n'+(H/'original_awb_live.js').read_text()
p=O/'original-awb-live.js';p.write_text(js)
subprocess.run(['node','--check',str(p)],check=True)
subprocess.run(['clang','-DCHECK','-Wall','-Wextra','-Werror',str(H/'original_awb_live.c'),'-o','/private/tmp/check_awb_live'],check=True)
subprocess.run(['/private/tmp/check_awb_live'],check=True)
print(hashlib.sha256(js.encode()).hexdigest())

# Shared source algorithm state stays native; serialize its external metadata only.
from check_smartae_output_abi import main as check_smartae
check_smartae()
combined=js+'\n(function(){const previous=rpc.exports;\n'+(H/'smartae_output_abi.js').read_text()+"\nconst metadata=rpc.exports;rpc.exports={load:()=>previous.load(),selectmode:v=>previous.selectmode(v),async stop(){const awb=await previous.stop();return {awb,metadata:metadata.stop()};}};})();\n"
p=O/'original-awb-smartae-live.js';p.write_text(combined)
subprocess.run(['node','--check',str(p)],check=True)
print('AWB + metadata',hashlib.sha256(combined.encode()).hexdigest())
