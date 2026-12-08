#!/usr/bin/env python3
"""Build fingerprint-bound OS4020 CFA trial scripts; static coverage is not device validation."""
import hashlib
import json
import re
import subprocess
from pathlib import Path
from check_legend_preview_original import elf
from prepare_ultra_cfa_candidate import HORIZONTAL

SRC = Path(__file__).resolve().parent
ROOT = SRC.parents[1]
PHASE_SHIFT = (SRC/'raw_cfa_phase_shift.c').read_text()
BAYER = ('RGGB', 'GRBG', 'BGGR', 'GBRG')
POSITION = ((0, 0), (1, 0), (1, 1), (0, 1))
SAVED_OUTPUT_POLICY = 'per-lens measured overrides; unverified routes remain trials'
AUTO_LOAD = """
try { send({event:'__leica_ready__',result:rpc.exports.load()}); }
catch(error) { send({event:'__leica_failed__',error:String(error),stack:error.stack}); }
"""


def document(path):
    text = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*', lambda m: '' if m[0].startswith('//') else m[0], path.read_text())
    return json.loads(text)


def permutation(actual, target):
    x, y = (a ^ b for a, b in zip(POSITION[actual], POSITION[target]))
    return ('identity', 'horizontal', 'vertical', 'full')[x + 2*y]


def saved_output_contracts(device):
    # Source sensor JSON is an input contract. Two genuine nezha tele M9s
    # decode as BGGR. Keep device-specific inputs and only cover the measured
    # mode/type/shape. Physical SDK input and the original configuration stay intact.
    if device == 'pudding':
        return [dict(sensorType=3, sensorMode=0, rawType=3, width=4096, height=3072,
                     savedOutputBayer=2, transform='horizontal')]
    if device == 'popsicle':
        # Main and ultra output are per-lens measured contracts; tele stays identity.
        return [
            dict(sensorType=3, sensorMode=0, rawType=2, width=4096, height=3072,
                 savedOutputBayer=2, transform='identity'),
            dict(sensorType=1, sensorMode=0, rawType=0, width=4096, height=3072,
                 savedOutputBayer=2, transform='phase-shift'),
            dict(sensorType=2, sensorMode=0, rawType=0, width=4096, height=3072,
                 savedOutputBayer=1, transform='phase-shift-x'),
        ]
    return []


def coverage(device, actual, official):
    rows = actual['CameraIdList']['CameraId']
    targets = {r['PhysicalId']: r for r in official['CameraIdList']['CameraId']}
    result = []
    for role, sensor_type, physical in [('main', 1, 1), ('ultra', 2, 3), ('tele', 3, 2 if device == 'pudding' else 5)]:
        row = next(r for r in rows if r['PhysicalId'] == physical)
        target = targets[3 if role == 'ultra' else 1 if role == 'main' else 2]
        inputs = sorted({row[k] for k in ('BayerPattern', 'BayerPattern2nd') if k in row})
        assert all(isinstance(v, int) and 0 <= v < 4 for v in inputs)
        source_input = target['BayerPattern']
        output = 2
        target_modes = {m['aispSensorMode'] for m in target['AispSensorModeInfoMap']}
        for mode in row['AispSensorModeInfoMap']:
            result.append(dict(role=role, sensorType=sensor_type, physicalId=physical,
                sensorMode=mode['aispSensorMode'], sensorModeList=mode['SensorModeList'],
                inputBayers=inputs, sourceInputBayer=source_input, targetBayer=output,
                conversions={BAYER[v]: permutation(v, output) for v in inputs},
                userRequestedSavedOutputPolicy=SAVED_OUTPUT_POLICY,
                targetHasSameMode=mode['aispSensorMode'] in target_modes,
                candidateEnabled=mode['aispSensorMode'] in target_modes,
                status='enabledForDeviceTrial' if mode['aispSensorMode'] in target_modes else 'targetModeMissing',
                runtimeVerified=False, imageVerified=False,
                guardedShape=[4096, 3072], rawTypes=inputs,
                configuredWidths=mode.get('imageWidthList'), configuredHeights=mode.get('imageHeightList'),
                limitation='Requires real StartParam, physical Bayer and audited RAW16/MIPI10 ownership contract; all other dimensions/modes skipped'))
    return result


def generate(device, bundle, firmware='OS4020'):
    assert firmware in ('OS4020', 'OS4040')
    actual_path = bundle/'odm/etc/camera/xiaomi/aispsensormodesettings.json'
    source_path = ROOT/'src/nezha28-native/odm/etc/camera/xiaomi/aispsensormodesettings.json'
    rows = coverage(device, document(actual_path), document(source_path))
    saved_contracts = saved_output_contracts(device)
    script = (SRC/'raw_cfa_layout.js').read_text()
    script = script.replace('// Full CFA tile-layout. Only verified-core pandora/popsicle main M9 RAWs.',
        '// Firmware-bound main/ultra/tele CFA device trial; no runtime/image validation claimed.')
    script = script.replace('// Pandora mode2 has the same observed RAW16 -> MIPI10 contract as mode0.',
        '// Configuration modes are candidates; real StartParam and the audited buffer contract are mandatory.')
    native = json.loads(re.search(r'^const nativeSource=(".*");$', script, re.M)[1])
    native += HORIZONTAL
    if device == 'popsicle':
        native += PHASE_SHIFT
    script = re.sub(r'^const nativeSource=".*";$', lambda m: 'const nativeSource='+json.dumps(native)+';', script, flags=re.M)
    script = re.sub(r"const nativeSourceSHA256='[a-f0-9]+';", "const nativeSourceSHA256='"+hashlib.sha256(native.encode()).hexdigest()+"';", script)
    old = "const swap=new NativeFunction(cm.raw_cfa_full_tile,'int',['pointer','ulong','uint','uint','ulong']);"
    script = script.replace(old, old+"\nconst horizontal=new NativeFunction(cm.raw_cfa_horizontal,'int',['pointer','ulong','uint','uint','ulong']);")
    if device == 'popsicle':
        binding = "const horizontal=new NativeFunction(cm.raw_cfa_horizontal,'int',['pointer','ulong','uint','uint','ulong']);"
        script = script.replace(binding, binding+"\nconst phaseShift=new NativeFunction(cm.raw_cfa_phase_shift,'int',['pointer','ulong','uint','uint','ulong']);")
        binding = "const phaseShift=new NativeFunction(cm.raw_cfa_phase_shift,'int',['pointer','ulong','uint','uint','ulong']);"
        script = script.replace(binding, binding+"\nconst phaseShiftX=new NativeFunction(cm.raw_cfa_phase_shift_x,'int',['pointer','ulong','uint','uint','ulong']);")
    build_id = elf(bundle/'odm/lib64/hw/camera.qcom.core.so')[1]
    script = re.sub(r'^const coreIds=.*;$', 'const coreIds='+json.dumps({device:' '.join(re.findall('..', build_id))})+';', script, flags=re.M)
    script = script.replace("const scope=actualDevice+' main M9';", "const scope=actualDevice+' "+firmware+" main/ultra/tele M9 trial';\nconst cfaCoverage="+json.dumps(rows,separators=(',',':'))+";\nconst savedOutputContracts="+json.dumps(saved_contracts,separators=(',',':'))+";")
    old = "if(p.sensorType!==1||!(p.sensorMode===0||(actualDevice==='pandora'&&p.sensorMode===2))||p.rawType!==0||p.width!==4096||p.height!==3072){skip('unsupported sensor/lens/mode/dimensions');return;}"
    # SDK DWARF: raw_type is AIspBayerPattern; init@0x4830c copies it to self+0x454.
    new = "const route=cfaCoverage.find(r=>r.candidateEnabled&&r.sensorType===p.sensorType&&r.sensorMode===p.sensorMode);\n   if(!route||!route.inputBayers.includes(p.rawType)||p.width!==4096||p.height!==3072){skip('unsupported sensor/lens/mode/dimensions '+JSON.stringify(p));return;}"
    assert script.count(old) == 1
    script = script.replace(old, new)
    script = script.replace("need(s.add(0x454).readS32()===0,'physical RGGB');", "const physicalBayer=s.add(0x454).readS32();\n   need(route.inputBayers.includes(physicalBayer),'physical Bayer differs from actual firmware configuration');\n   need(p.rawType===physicalBayer,'StartParam and physical Bayer differ');\n   const transform=route.conversions[['RGGB','GRBG','BGGR','GBRG'][physicalBayer]];")
    old_transform = "   const transform=route.conversions[['RGGB','GRBG','BGGR','GBRG'][physicalBayer]];"
    assert script.count(old_transform) == 1
    script = script.replace(old_transform, """   // Keep physical input admission separate from the final serialized RAW phase.
   const saved=savedOutputContracts.find(r=>r.sensorType===p.sensorType&&r.sensorMode===p.sensorMode&&r.rawType===p.rawType&&r.width===p.width&&r.height===p.height);
   if((actualDevice==='pudding'||actualDevice==='popsicle')&&p.sensorType===3&&!saved){skip('unverified tele saved-output CFA contract '+JSON.stringify(p));return;}
   const outputBayer=saved?saved.savedOutputBayer:route.targetBayer;
   const transform=saved?saved.transform:route.conversions[['RGGB','GRBG','BGGR','GBRG'][physicalBayer]];""")
    script = script.replace('this.run={id,self:s,', 'this.run={id,route,physicalBayer,transform,self:s,')
    script = script.replace('this.run={id,route,physicalBayer,transform,', 'this.run={id,route,physicalBayer,outputBayer,transform,')
    script = script.replace("need(q.c.self.add(0x454).readS32()===0,'physical CFA changed');", "need(q.c.self.add(0x454).readS32()===q.c.physicalBayer,'physical CFA changed');")
    script = script.replace("const start=Date.now();need(swap(now.data,now.bytes,4096,3072,5120)===1,'native transform bounds');", "const start=Date.now();\n   if(q.c.transform==='full'||q.c.transform==='vertical')need(swap(now.data,now.bytes,4096,3072,5120)===1,'native full transform bounds');\n   if(q.c.transform==='horizontal'||q.c.transform==='vertical')need(horizontal(now.data,now.bytes,4096,3072,5120)===1,'native horizontal transform bounds');")
    if device == 'popsicle':
        dispatch = "   if(q.c.transform==='horizontal'||q.c.transform==='vertical')need(horizontal(now.data,now.bytes,4096,3072,5120)===1,'native horizontal transform bounds');"
        script = script.replace(dispatch, dispatch+"\n   if(q.c.transform==='phase-shift')need(phaseShift(now.data,now.bytes,4096,3072,5120)===1,'native phase-shift bounds');")
        dispatch = "   if(q.c.transform==='phase-shift')need(phaseShift(now.data,now.bytes,4096,3072,5120)===1,'native phase-shift bounds');"
        script = script.replace(dispatch, dispatch+"\n   if(q.c.transform==='phase-shift-x')need(phaseShiftX(now.data,now.bytes,4096,3072,5120)===1,'native phase-shift-x bounds');")
    script = script.replace("inputCfa:'RGGB',outputCfa:'BGGR'", "inputCfa:['RGGB','GRBG','BGGR','GBRG'][q.c.physicalBayer],outputCfa:['RGGB','GRBG','BGGR','GBRG'][q.c.route.targetBayer],role:q.c.route.role,sensorMode:q.c.route.sensorMode,runtimeVerified:false")
    script = script.replace("outputCfa:['RGGB','GRBG','BGGR','GBRG'][q.c.route.targetBayer]", "outputCfa:['RGGB','GRBG','BGGR','GBRG'][q.c.outputBayer]")
    script = script.replace("layout:'full CFA tile-layout'", "layout:q.c.transform+' CFA tile-layout'")
    if device == 'popsicle':
        script = script.replace("layout:q.c.transform+' CFA tile-layout'", "layout:q.c.transform==='phase-shift'?'phase shift XY with reflect101 border':q.c.transform==='phase-shift-x'?'phase shift X with reflect101 border':q.c.transform+' CFA tile-layout'")
        script = script.replace('allSampleValuesPreserved:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true', "allSampleValuesPreserved:q.c.transform!=='phase-shift'&&q.c.transform!=='phase-shift-x',phaseOffset:q.c.transform==='phase-shift'?[1,1]:q.c.transform==='phase-shift-x'?[1,0]:null,edgePolicy:q.c.transform==='phase-shift'||q.c.transform==='phase-shift-x'?'reflect101':null,interiorSamplesExact:true,greenPositionsMatchedToBayer:true,physicalBayerUnchanged:true")
    script = script.replace('converted:0,rejected:', 'converted:0,identity:0,rejected:')
    script = script.replace('q.c.converted=true;stats.converted++;',
        "q.c.converted=true;if(q.c.transform==='identity')stats.identity++;else stats.converted++;")
    script = script.replace("event:'raw-cfa-layout-converted'", "event:q.c.transform==='identity'?'raw-cfa-layout-identity':'raw-cfa-layout-converted'")
    script += AUTO_LOAD
    output = bundle/'adapted'; output.mkdir(exist_ok=True)
    path = output/'raw-cfa-candidate.js'; path.write_text(script)
    subprocess.run(['node', '--check', str(path)], check=True)
    report = dict(device=device, runtimeVerified=False, imageVerified=False, releaseReady=False,
        userRequestedSavedOutputPolicy=SAVED_OUTPUT_POLICY,
        sourceConfigSHA256=hashlib.sha256(source_path.read_bytes()).hexdigest(),
        actualConfigSHA256=hashlib.sha256(actual_path.read_bytes()).hexdigest(),
        coreSHA256=hashlib.sha256((bundle/'odm/lib64/hw/camera.qcom.core.so').read_bytes()).hexdigest(),
        scriptSHA256=hashlib.sha256(path.read_bytes()).hexdigest(),
        summary=dict(enabledForDeviceTrial=sum(r['candidateEnabled'] for r in rows),
            targetModeMissing=sum(not r['candidateEnabled'] for r in rows),
            runtimeVerified=0, imageVerified=0,
            unknownSensorModes='skipped and logged', otherShapes='skipped and logged',
            modeMapping='Static same-mode configuration match only; real StartParam routing remains to be verified'),
        savedOutputContracts=saved_contracts, rows=rows)
    (output/'coverage.json').write_text(json.dumps(report, indent=2)+'\n')
    print(device, len(rows), 'CFA mode rows; static candidate only')
    return report


if __name__ == '__main__':
    for device in ('pudding', 'popsicle'):
        generate(device, ROOT/'evidence/install-20261015'/('os4020-'+device))
