#!/usr/bin/env python3
"""Check v73 source CV mode probe against exact ELF/configs and host lifecycle; no phone access."""
import hashlib,json,struct,subprocess
from pathlib import Path
from check_legend_preview_original import elf
ROOT=Path(__file__).resolve().parents[2];SRC=Path(__file__).resolve().parent
P=ROOT/'evidence/leica-moment-nezha28/phone-integration'
script=SRC/'probe_lens_contract_source_modes_v73.js'
spec=json.loads(subprocess.check_output(['node','-e','process.stdout.write(JSON.stringify(require(process.argv[1]).spec))',str(script)],text=True))
checks=[];modules={}
for key in ['core','iq']:
    s=spec[key];path=P/('target-'+s['name']);row=elf(path);modules[key]=row
    assert hashlib.sha256(row[0]).hexdigest()==s['sha256'] and row[1]==s['buildId']
for suffix,va,head,ret,args in spec['exports']:
    actual=dict(modules['core'][2])['_ZN4CamX17TuningDataManager'+suffix]
    assert actual==va and modules['core'][4](va,16).hex()==head
    checks.append({'kind':'export','suffix':suffix,'va':hex(va),'head':head,'returnType':ret,'argumentTypes':args})
for key,va in spec['queries']:
    read=modules[key][4]
    assert read(va,16).hex()=='3f2303d5fd7bbaa9fc6f01a9fa6702a9'
    for off,word in [(0x28,0xaa0403fc),(0x30,0x2a0303f5),(0x34,0xaa0203f6)]:
        assert read(va+off,4)==struct.pack('<I',word)
    checks.append({'kind':'query','owner':key,'va':hex(va),'typedSignature':'pointer(pointer,pointer,pointer,uint,pointer)'})
assert modules['core'][4](0x15f53d4,4)==struct.pack('<I',0xf900801f)
files=[]
for lens in spec['lenses']:
    name={'ultra':'com.qti.tuned.nezha_ofilm_s5kjn5_ultra_i.bin','tele':'com.qti.tuned.nezha_semco_s5khpe_tele_i.bin'}[lens['lens']]
    path=P/'v65-source-lens-tuning/odm/lib64/camera'/name;b=path.read_bytes()
    assert len(b)==lens['bytes'] and hashlib.sha256(b).hexdigest()==lens['sha256']
    assert b.startswith(b'QTI Chromatix Header')
    sections=[struct.unpack_from('<3I',b,o) for o in range(0xa8,0xd8,12)]
    assert {k for k,o,n in sections}=={0,1,2,3}
    assert all(o>=0xd8 and n>0 and o+n<=len(b) for k,o,n in sections)
    for (_,a,n),(_,c,m) in zip(sorted(sections,key=lambda r:r[1]),sorted(sections,key=lambda r:r[1])[1:]):assert a+n<=c
    section={k:(o,n) for k,o,n in sections};assert section[0][1]%32==0 and section[3][1]%12==0
    files.append({'lens':lens['lens'],'file':str(path),'bytes':len(b),'sha256':lens['sha256'],'sections':sections,'nativeStagePath':lens['path'],'extractedFrom':str(ROOT/'src/nezha28-images/odm.img'),'nativeParsed':False})
text=script.read_text();assert 'Interceptor' not in text and 'D2Ev' not in text and 'args[0]=' not in text
assert "if(started||stopped)return" in text and "stopNativeReads:false,stopNativeCalls:false" in text
assert 'sourceFileHashRequiresHostVerification:true' in text
assert spec['names']==['cv122_ipe_v2'] and len(spec['contexts'])==2
assert [r['sensorModes'] for r in spec['lenses']]==[[1,4],[1,4,15]]
assert [(r['usecase'],r['stage'],r['submode']) for r in spec['contexts']]==[(0,7,0),(0,0,0)]
subprocess.run(['node','--check',str(script)],check=True)
subprocess.run(['python3',str(SRC/'check_lens_contract_sensor_modes.py')],check=True)
subprocess.run(['node',str(SRC/'check_lens_contract_source_modes_v73.js')],check=True)
result={'passed':True,'offlineOnly':True,'phoneAccess':False,'nativeExecuted':False,'sourceSha256':hashlib.sha256(script.read_bytes()).hexdigest(),'elfChecks':checks,'sourceFiles':files,'contexts':spec['contexts'],'expectedQueries':20,'expectedTypedGetterCalls':40,'managersRetainedUntilOwnedProviderRestart':True,'newHooks':0,'routingChanged':False,'metadataWritten':False,'limits':['Source bin header/sections do not prove parsed profile nodes or successful native queries.','Native queries use two independent original managers; target sensor/tree ownership is not mapped and no ISP request is routed.','Root must verify exact staged file byte counts/SHA and run an independent owned provider with --load and --restart-provider before any script unload.','The target ultra/tele sensors differ from source; complete hardware tuning is not transplanted.']}
(P/'lens_contract-source-modes-v73-elf-check.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'passed':True,'elfChecks':len(checks),'sourceFiles':len(files),'expectedQueries':20,'sourceSha256':result['sourceSha256'],'phoneAccess':False}))
