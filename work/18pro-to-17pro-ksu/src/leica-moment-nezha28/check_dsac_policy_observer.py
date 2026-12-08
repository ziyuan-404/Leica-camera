#!/usr/bin/env python3
"""Verify actual-target DSAC six whole entries and exact consumed field sites."""
import hashlib
import json
import struct
import subprocess
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT

source=ROOT/'src/leica-moment-nezha28/observe_dsac_policy_trial.js'
spec=json.loads(subprocess.check_output(['node','-e','console.log(JSON.stringify(require(process.argv[1]).spec))',str(source)],text=True))
p=ROOT/'evidence/leica-moment-nezha28/phone-integration/target-libcom.xiaomi.dsac.so'
data,bid,syms,relocs,read=elf(p);symbols=dict(syms)
assert hashlib.sha256(data).hexdigest()==spec['sha256'] and bid==spec['buildId']
assert spec['artifactRole']=='actual-target-original-dsac' and spec['detailLimitPerEntry']==16
names={
 'mask':'_ZN4dsac10TaskPolicy11getAlgoMaskERK15SupportDSACInfo',
 'algoDelay':'_ZN4dsac10TaskPolicy18isAlgoProcessDelayEj',
 'storageDelay':'_ZN4dsac10TaskPolicy19getStorageDelayTimeERN7midebug15DelayPolicyTypeE',
 'timer':'_ZN4dsac17LoadingController23updateLoadingDelayTimerERN7midebug15DelayPolicyTypeE',
 'loading':'_ZN4dsac17LoadingController18processLoadingTaskENSt3__110shared_ptrINS_11StorageTaskEEE',
 'cancel':'_ZN4dsac17LoadingController23cancelLoadingDelayTimerEv',
}
phoff=struct.unpack_from('<Q',data,32)[0];phsize,phcount=struct.unpack_from('<HH',data,54)
executable=[]
for i in range(phcount):
 ph=struct.unpack_from('<IIQQQQQQ',data,phoff+i*phsize)
 if ph[0]==1 and ph[1]&1:executable.append((ph[3],ph[3]+ph[5]))
entries=[]
assert len(spec['entries'])==6 and {e['kind'] for e in spec['entries']}==set(names)
for e in spec['entries']:
 assert symbols[names[e['kind']]]==e['va']
 assert read(e['va'],16).hex()==e['head']
 assert e['head'].startswith('3f2303d5')
 assert any(start<=e['va'] and e['va']+16<=end for start,end in executable)
 entries.append({**e,'symbol':names[e['kind']],'wholeEntryExecutableSpan':True})
fields=[]
for va,word,meaning in [
 (0xf80c4,0x2944d033,'SupportInfo+24/+28 sceneType/operation consumed by original mask'),
 (0xf80c8,0xb9400038,'SupportInfo+0 original algoId'),
 (0xf80cc,0x3940143b,'SupportInfo+5 original raw boolean'),
 (0xf80d0,0xf9400436,'SupportInfo+8 original map/cache identifier'),
 (0xfa154,0x39401037,'SupportInfo+4 raw boolean used by original QuickShot'),
 (0xfa158,0xf9400c35,'SupportInfo+18 metadata pointer used by original QuickShot; observer does not dereference'),
 (0xfebfc,0xaa0103f3,'getStorageDelayTime saves caller-owned policy reference x1'),
 (0xfd548,0x52881008,'isAlgoProcessDelay compares original mask with4080'),
 (0xfd54c,0x6a08003f,'isAlgoProcessDelay consumes unsigned mask arg1'),
 (0x80a48,0x91046008,'updateTimer uses LoadingController+118 atomic state'),
 (0x80a4c,0x88dffd08,'updateTimer original 32-bit load state'),
 (0x8d750,0x91043297,'actual CameraOpt listener top-state at LoadingController+10c'),
 (0x85628,0xf9400028,'processLoadingTask reads shared_ptr object pointer from x1'),
 (0x85638,0xf9405513,'processLoadingTask reads task+a8 raw64 identifier'),
 (0xd6194,0xb940ca31,'IForm storage-category counter reads task+c8'),
]:
 actual=struct.unpack('<I',read(va,4))[0];assert actual==word,(hex(va),hex(actual),hex(word))
 fields.append({'va':hex(va),'word':f'{actual:08x}','meaning':meaning})
core=ROOT/'evidence/leica-moment-nezha28/phone-integration/target-libmicamera_hal_core.so'
cd,cb,_,_,cr=elf(core);assert hashlib.sha256(cd).hexdigest()=='1113d84f36cf94f185ae6a20fe3188f1546483fa68473d065fe88960acd53056'
for va,word in [(0x29a7c8,0xb940cf03),(0x29a7cc,0xb903be63),(0x2a6bc0,0xb943bc09),(0x2a6bd8,0x2904abe9)]:
 assert struct.unpack('<I',cr(va,4))[0]==word
 fields.append({'owner':'targetCore','va':hex(va),'word':f'{word:08x}','meaning':'PhgCreateInfo+cc -> Photographer+3bc -> SupportInfo+24, distinct from StorageTask category'})
result={'passed':True,'readOnly':True,'offlineOnly':True,'nativeExecuted':False,'actualRuntimePolicyProven':False,
 'observerSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'targetDSAC':{'sha256':spec['sha256'],'buildId':bid},
 'targetCore':{'sha256':hashlib.sha256(cd).hexdigest(),'buildId':cb},'entries':entries,'fieldChecks':fields,
 'limits':['Masks, delay enum/state, frame/task IDs are original observed raw values; no guessed alias or low/high split','No claim of successful foreground automatic completion before runtime','Stop retains listeners; runner must restart owned provider before session detach without script unload','Code/module mapping may change concurrently; guards and retention do not prove Frida transaction safety']}
out=ROOT/'evidence/leica-moment-nezha28/dsac-policy-observer-elf-check.json';out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'passed':True,'entries':len(entries),'fieldChecks':len(fields),'observerSha256':result['observerSha256'],'output':str(out)}))
