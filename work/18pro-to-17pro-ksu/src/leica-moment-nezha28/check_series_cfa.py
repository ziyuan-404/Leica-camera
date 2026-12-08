#!/usr/bin/env python3
"""Check all CFA permutations and generated per-lens/mode guard coverage offline."""
import json
import re
import subprocess
import tempfile
from pathlib import Path
from prepare_series_cfa import SRC, ROOT, HORIZONTAL, PHASE_SHIFT, AUTO_LOAD, generate, permutation, saved_output_contracts, SAVED_OUTPUT_POLICY, document


def main():
    expected = [['identity','horizontal','full','vertical'],
                ['horizontal','identity','vertical','full'],
                ['full','vertical','identity','horizontal'],
                ['vertical','full','horizontal','identity']]
    assert [[permutation(a,b) for b in range(4)] for a in range(4)] == expected
    original = (SRC/'raw_cfa_layout.c').read_text()
    helpers = original[original.index('static unsigned get('):original.index('int main(void)')]
    code = original[:original.index('#ifdef TEST_RAW_CFA')]+HORIZONTAL+'\n#include <assert.h>\n#include <string.h>\n'+helpers+r'''
int main(void) {
    for(unsigned low=0;low<256;low++) for(unsigned operation=0;operation<4;operation++) {
        uint8_t frame[48], before[48];memset(frame,0xa5,sizeof frame);
        for(unsigned y=0;y<4;y++)for(unsigned x=0;x<8;x++)put(frame+y*12,x,(low+x*97+y*173)%1024);
        memcpy(before,frame,sizeof frame);
        if(operation&2)assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12));
        if(operation&1)assert(raw_cfa_horizontal(frame,sizeof frame,8,4,12));
        for(unsigned y=0;y<4;y++) {
            for(unsigned x=0;x<8;x++)assert(get(frame+y*12,x)==get(before+(y^((operation&2)?1:0))*12,x^((operation==1||operation==2)?1:0)));
            assert(!memcmp(frame+y*12+10,before+y*12+10,2));
        }
        if(operation&2)assert(raw_cfa_full_tile(frame,sizeof frame,8,4,12));
        if(operation&1)assert(raw_cfa_horizontal(frame,sizeof frame,8,4,12));
        assert(!memcmp(frame,before,sizeof frame));
    }
    uint8_t frame[24]={0};assert(!raw_cfa_horizontal(frame,23,8,2,12));assert(!raw_cfa_horizontal(frame,24,8,2,9));assert(!raw_cfa_horizontal(frame,24,6,2,12));
}
'''
    with tempfile.TemporaryDirectory(prefix='series-cfa-') as directory:
        path = Path(directory); (path/'check.c').write_text(code)
        subprocess.run(['cc','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',str(path/'check.c'),'-o',str(path/'check')],check=True)
        subprocess.run([str(path/'check')],check=True)
    original_js = (SRC/'raw_cfa_layout.js').read_text()
    # Every existing SDK, caller, buffer ownership and codec guard must survive.
    preserved = [line.strip() for line in original_js.splitlines() if ('need(' in line or 'specs=' in line) and not any(x in line for x in ['physical RGGB','physical CFA changed','native transform bounds'])]
    expected_contracts = {
        'pudding':[dict(sensorType=3,sensorMode=0,rawType=3,width=4096,height=3072,
                        savedOutputBayer=2,transform='horizontal')],
        'popsicle':[dict(sensorType=3,sensorMode=0,rawType=2,width=4096,height=3072,
                         savedOutputBayer=2,transform='identity'),
                    dict(sensorType=1,sensorMode=0,rawType=0,width=4096,height=3072,
                         savedOutputBayer=2,transform='phase-shift'),
                    dict(sensorType=2,sensorMode=0,rawType=0,width=4096,height=3072,
                         savedOutputBayer=1,transform='phase-shift-x')],
    }
    official = document(ROOT/'src/nezha28-native/odm/etc/camera/xiaomi/aispsensormodesettings.json')
    official_by_physical = {r['PhysicalId']: r for r in official['CameraIdList']['CameraId']}
    source_physical = {'main': 1, 'ultra': 3, 'tele': 2}
    generated = {}
    with tempfile.TemporaryDirectory(prefix='series-cfa-bundles-') as temporary:
      temporary = Path(temporary)
      for device in ('pudding','popsicle'):
        source_bundle = ROOT/'evidence/install-20261015'/('os4020-'+device)
        bundle = temporary/device
        for relative in ('odm/etc/camera/xiaomi/aispsensormodesettings.json',
                         'odm/lib64/hw/camera.qcom.core.so'):
            target = bundle/relative
            target.parent.mkdir(parents=True,exist_ok=True)
            target.symlink_to(source_bundle/relative)
        report = generate(device,bundle)
        rows = report['rows']; assert {r['role'] for r in rows} == {'main','ultra','tele'}
        assert report['userRequestedSavedOutputPolicy'] == SAVED_OUTPUT_POLICY
        assert all(r['targetBayer'] == 2 and r['userRequestedSavedOutputPolicy'] == SAVED_OUTPUT_POLICY for r in rows)
        assert all(r['sourceInputBayer'] == official_by_physical[source_physical[r['role']]]['BayerPattern'] for r in rows)
        assert all(r['conversions'] == {['RGGB','GRBG','BGGR','GBRG'][raw]: permutation(raw,2) for raw in r['inputBayers']} for r in rows)
        contracts = saved_output_contracts(device)
        assert report['savedOutputContracts'] == contracts
        assert contracts == expected_contracts[device]
        assert report['summary']['enabledForDeviceTrial']+report['summary']['targetModeMissing'] == len(rows)
        assert len({(r['sensorType'],r['sensorMode']) for r in rows}) == len(rows)
        assert all(not r['runtimeVerified'] and not r['imageVerified'] for r in rows)
        assert all(r['targetBayer'] == 2 for r in rows if r['role'] != 'tele')
        script = (bundle/'adapted/raw-cfa-candidate.js').read_text()
        assert script.endswith(AUTO_LOAD) and script.count('result:rpc.exports.load()') == 1
        if device == 'popsicle':
            assert 'const phaseShift=new NativeFunction(cm.raw_cfa_phase_shift,' in script
            assert 'const phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x,' in script
            assert "q.c.transform==='phase-shift'" in script
            assert "q.c.transform==='phase-shift-x'" in script
            assert "phaseOffset:q.c.transform==='phase-shift'?[1,1]:q.c.transform==='phase-shift-x'?[1,0]:null" in script
            assert "edgePolicy:q.c.transform==='phase-shift'||q.c.transform==='phase-shift-x'?'reflect101':null" in script
            assert "allSampleValuesPreserved:q.c.transform!=='phase-shift'&&q.c.transform!=='phase-shift-x'" in script
            assert "layout:q.c.transform==='phase-shift'?'phase shift XY with reflect101 border':q.c.transform==='phase-shift-x'?'phase shift X with reflect101 border'" in script
            assert 'interiorSamplesExact:true' in script
        else:
            assert 'raw_cfa_phase_shift' not in script and 'phaseShift' not in script
            assert "layout:q.c.transform+' CFA tile-layout'" in script
            assert 'allSampleValuesPreserved:true,greenPositionsMatchedToBayer:true' in script
        # The retained loader waits for these messages; exercise both outcomes.
        ready_probe = '''const assert=require('assert');for(const fail of [false,true]){let calls=0;let messages=[];const rpc={exports:{load(){calls++;if(fail)throw Error('guard rejected');return {armed:true};}}};function send(value){messages.push(value);}'''+AUTO_LOAD+'''assert.equal(calls,1);assert.equal(messages.length,1);assert.equal(messages[0].event,fail?'__leica_failed__':'__leica_ready__');if(!fail)assert(messages[0].result.armed);}'''
        subprocess.run(['node','-e',ready_probe],check=True)
        assert all(line in script for line in preserved)
        assert "q.c.self.add(0x454).readS32()===q.c.physicalBayer" in script
        assert "route.inputBayers.includes(physicalBayer)" in script
        native = json.loads(re.search(r'^const nativeSource=(".*");$',script,re.M)[1])
        assert native == original+HORIZONTAL+(PHASE_SHIFT if device=='popsicle' else '')
        # raw_type is Bayer, not a RAW codec: all configured Bayer inputs pass;
        # unsupported routes, Bayer values, shapes and profile/run mismatches fail.
        start = script.index('const route=cfaCoverage.find(')
        gate = script[start:script.index("\n   if(s.add",start)]
        probe = 'const cfaCoverage='+json.dumps(rows)+'; function accepted(p){function skip(){};'+gate+'return true;}\n'
        physical_start = script.index('const physicalBayer=s.add(0x454).readS32();')
        physical_gate = script[physical_start:script.index('// Keep physical input',physical_start)]
        probe += 'function physicalAccepted(route,p,value){const s={add(){return{readS32(){return value;}}}};function need(ok,label){if(!ok)throw Error(label);}'+physical_gate+'return true;}\n'
        transform_start = script.index('const transform=saved?',physical_start)
        output_gate = script[physical_start:script.index(';',transform_start)+1]
        probe += 'const actualDevice='+json.dumps(device)+'; const savedOutputContracts='+json.dumps(contracts)+';\n'
        probe += 'function outputAccepted(route,p,value){const s={add(){return{readS32(){return value;}}}};function skip(){};function need(ok,label){if(!ok)throw Error(label);}'+output_gate+'return {outputBayer,transform};}\n'
        probe += '''const assert=require('assert');for(const r of cfaCoverage){assert.deepEqual(r.rawTypes,r.inputBayers);for(let rawType=-1;rawType<=4;rawType++){const p={sensorType:r.sensorType,sensorMode:r.sensorMode,rawType,width:4096,height:3072};assert.equal(!!accepted(p),r.candidateEnabled&&r.inputBayers.includes(rawType));for(const change of [{sensorMode:999},{sensorType:99},{width:4080},{height:2304}])assert(!accepted({...p,...change}));for(let physical=-1;physical<=4;physical++){const valid=r.inputBayers.includes(physical)&&physical===rawType;if(valid)assert(physicalAccepted(r,p,physical));else assert.throws(()=>physicalAccepted(r,p,physical));}}}
const tele=cfaCoverage.find(r=>r.role==='tele'&&r.sensorMode===0);const actualRaw='''+str(3 if device=='pudding' else 2)+''';assert(accepted({sensorType:3,sensorMode:0,rawType:actualRaw,width:4096,height:3072}));assert.equal(tele.conversions[['RGGB','GRBG','BGGR','GBRG'][actualRaw]],'''+json.dumps(permutation(3 if device=='pudding' else 2,2))+''');'''
        probe += '''
// The original input/config table above is unchanged. Only an exact saved
// output contract may override it; other tele rows remain skipped.
for(const r of cfaCoverage)for(const rawType of r.inputBayers){
 const p={sensorType:r.sensorType,sensorMode:r.sensorMode,rawType,width:4096,height:3072};
 const result=outputAccepted(r,p,rawType);
 const saved=savedOutputContracts.find(c=>c.sensorType===p.sensorType&&c.sensorMode===p.sensorMode&&c.rawType===rawType&&c.width===p.width&&c.height===p.height);
 if(saved)assert.deepEqual(result,{outputBayer:saved.savedOutputBayer,transform:saved.transform});
 else if(r.sensorType===3)assert.equal(result,undefined);
 else assert.deepEqual(result,{outputBayer:r.targetBayer,transform:r.conversions[['RGGB','GRBG','BGGR','GBRG'][rawType]]});
}
{
 const saved=savedOutputContracts[0],teleRows=cfaCoverage.filter(r=>r.sensorType===3);
 const p={sensorType:3,sensorMode:saved.sensorMode,rawType:saved.rawType,width:saved.width,height:saved.height};
 for(const change of [{sensorMode:999},{sensorMode:15},{sensorMode:4},{sensorMode:10},{width:4080},{height:2304}]){
  const route=teleRows.find(r=>r.sensorMode===(change.sensorMode??p.sensorMode))||tele;
  assert.equal(outputAccepted(route,{...p,...change},p.rawType),undefined);
 }
 for(const change of [{rawType:(saved.rawType+1)%4}]){
  const route=teleRows.find(r=>r.sensorMode===p.sensorMode)||tele;
  assert.throws(()=>outputAccepted(route,{...p,...change},p.rawType));
 }
}
        {
 const saved=savedOutputContracts.find(c=>c.sensorType===1);
 if(saved){
  const main=cfaCoverage.find(r=>r.role==='main'&&r.sensorMode===saved.sensorMode);
  const p={sensorType:saved.sensorType,sensorMode:saved.sensorMode,rawType:saved.rawType,width:saved.width,height:saved.height};
  assert.deepEqual(outputAccepted(main,p,p.rawType),{outputBayer:saved.savedOutputBayer,transform:'phase-shift'});
  for(const change of [{sensorMode:999},{sensorType:3},{width:4080},{height:2304}]){
   const result=outputAccepted(main,{...p,...change},p.rawType);
   assert.notEqual(result&&result.transform,'phase-shift');
  }
  const badRaw={...p,rawType:(saved.rawType+1)%4};
  assert.throws(()=>outputAccepted(main,badRaw,badRaw.rawType));
 }
}
        {
         const saved=savedOutputContracts.find(c=>c.sensorType===2);
         if(saved){
          const ultra=cfaCoverage.find(r=>r.role==='ultra'&&r.sensorMode===saved.sensorMode);
          const p={sensorType:saved.sensorType,sensorMode:saved.sensorMode,rawType:saved.rawType,width:saved.width,height:saved.height};
          assert(accepted(p));
          assert.deepEqual(outputAccepted(ultra,p,p.rawType),{outputBayer:1,transform:'phase-shift-x'});
          for(const change of [{sensorMode:999},{sensorMode:15},{width:4080},{height:2304}]){
           const result=outputAccepted(ultra,{...p,...change},p.rawType);
           assert.notEqual(result&&result.transform,'phase-shift-x');
           assert(!accepted({...p,...change}));
          }
          const otherSensor={...p,sensorType:1};
          assert.notEqual(outputAccepted(ultra,otherSensor,p.rawType).transform,'phase-shift-x');
          const badRaw={...p,rawType:1};
          assert.throws(()=>outputAccepted(ultra,badRaw,p.rawType));
          assert(!accepted(badRaw));
         }
        }
'''
        subprocess.run(['node','-e',probe],check=True)
        generated[device]={'savedOutputContracts':contracts,'coverageSummary':report['summary'],
                           'profileRows':len(rows),'scriptSHA256':report['scriptSHA256']}
    result = {'passed':True,'permutationAndSyntheticNativeTests':'PASS',
              'generated':generated}
    print('PASS: CFA permutations, MIPI10 bounds/padding; Pudding/Popsicle syntax and native checks; per-lens exact saved-output contracts')
    print(json.dumps(result,ensure_ascii=False))


if __name__ == '__main__':
    main()
