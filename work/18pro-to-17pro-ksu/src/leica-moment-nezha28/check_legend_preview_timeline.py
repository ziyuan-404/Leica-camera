#!/usr/bin/env python3
"""Read actual source ELF field sites; no source/native execution or phone calls."""
import hashlib,json,re,struct,subprocess,sys
from pathlib import Path
from check_legend_preview_original import elf
from check_snapshot_request_abi import ROOT

def main():
 s=ROOT/'src/leica-moment-nezha28';candidate=s/'observe_legend_preview_timeline_trial.js'
 t=candidate.read_text();baseline=(s/'observe_legend_preview_ranges_trial.js').read_text()
 oldspec=re.search(r'const legendPreviewSpec = (\{.*?\n\});',baseline,re.S).group(1)
 assert re.search(r'const legendPreviewSpec = (\{.*?\n\});',t,re.S).group(1)==oldspec
 spec=json.loads(oldspec);p=ROOT/'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so'
 data,bid,syms,relocs,read=elf(p)
 assert hashlib.sha256(data).hexdigest()==spec['sha256'] and bid==spec['buildId']
 sites=[
  (0xe14c,0x39408268,'ldrb w8,[x19,+20] original copy/bypass branch'),
  (0xe154,0x54000a81,'b.ne e2a4 else original miCopyBuffer'),
  (0xe160,0x94004418,'BL original miCopyBuffer PLT'),
  (0xe3e4,0x39408668,'ldrb w8,[x19,+21] raw candy/process flag'),
  (0xd10c,0x385c83a8,'load non-object temporary; no ownership inference'),
  (0xd114,0x39008a69,'strb w9,[x19,+22] initialized byte'),
  (0xce1c,0x39409a68,'ldrb w8,[x19,+26] legend byte'),
  (0xce20,0x7100091f,'cmp legend,2'),
  (0xce48,0x52800068,'mov w8,3 M3 ParamMode'),
  (0xce54,0xb9007268,'str w8,[x19,+70] 32-bit parameter mode'),
  (0xce78,0x94004836,'BL ParamManager getParamInstance'),
  (0xce84,0xf9003e60,'str x0,[x19,+78] pointer'),
  (0xcf58,0xf9004260,'str x0,[x19,+80] primary trigger pointer'),
  (0xd094,0xf9004660,'str x0,[x19,+88] secondary trigger pointer'),
  (0xdc18,0xf9004a60,'str x0,[x19,+90] filter pointer'),
  (0xcc90,0xf9005260,'str x0,[x19,+a0] LUT pointer'),
  (0xcca0,0xf9005660,'str x0,[x19,+a8] shading pointer')]
 for va,word,meaning in sites: assert struct.unpack('<I',read(va,4))[0]==word,(hex(va),meaning)
 for e in spec['entries']:assert read(e['va'],16).hex()==e['head']
 assert read(0x6dd7,80).split(b'\0')[0]==b'com.xiaomi.sessionparams.stylizationType'
 assert read(0x636e,80).split(b'\0')[0]==b'com.xiaomi.sessionparams.legendMode'
 assert read(0x6c66,100).split(b'\0')[0]==b'/odm/etc/camera/leica_filter_param_m3.bin'
 assert relocs[0x20d50]['symbol']=='_ZN19MiLeicaFilterPlugin17m_algoForceEnableE'
 fields={0x20:1,0x21:1,0x22:1,0x70:4,0x78:8,0x80:8,0x88:8,0x90:8,0xa0:8,0xa8:8}
 for off,width in fields.items():assert off+width<=0xd4
 sourcebin=ROOT/'src/nezha28-native/odm/etc/camera/leica_filter_param_m3.bin'
 assert sourcebin.stat().st_size==93170 and hashlib.sha256(sourcebin.read_bytes()).hexdigest()=='6e9217ee8c59872a3d700614681c30742df01d9bc9b44b7f2a170eeaab68052b'
 result={'passed':True,'offlineOnly':True,'nativeExecuted':False,'candidateSha256':hashlib.sha256(candidate.read_bytes()).hexdigest(),'pluginSha256':spec['sha256'],'pluginBuildId':bid,'originalWholeEntryGuardsUnchanged':True,'fieldsWithinExistingObjectSpan':{hex(k):v for k,v in fields.items()},'actualElfSites':[{'va':hex(a),'word':hex(b),'meaning':c}for a,b,c in sites],'sourceM3ParameterSha256':hashlib.sha256(sourcebin.read_bytes()).hexdigest(),'limitations':['Byte21 is a raw source flag, not proof of GPU or async worker status.','Pointer values are read without dereferencing pointees; no owner or deep object schema guarantee.','Runtime lifetime/readability races remain; mapping checks do not lock original source object.','No per-lens correctness or metadata/algorithm mutation claimed.']}
 out=ROOT/'evidence/leica-moment-nezha28/preview-timeline-elf-check.json';out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
