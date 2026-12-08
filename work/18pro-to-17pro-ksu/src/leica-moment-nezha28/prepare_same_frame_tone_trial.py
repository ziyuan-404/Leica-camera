#!/usr/bin/env python3
"""Bounded original-private-helper trial; copies only exact-frame actual metadata."""
from pathlib import Path
import argparse
import json
import subprocess
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--aec-trial',type=Path,help='Combine a reviewed bounded AEC trial, preserving top-level native owners')
args=parser.parse_args()
h=Path(__file__).resolve().parent
out=h.parents[1]/'evidence/leica-moment-nezha28/resume-20261009/gamma-raw-fix'
code=(h/'same_frame_tone_cache.c').read_text()
subprocess.run(['clang','-DCHECK','-Wall','-Wextra','-Werror',str(h/'same_frame_tone_cache.c'),'-o','/private/tmp/check_same_frame_tone'],check=True)
subprocess.run(['/private/tmp/check_same_frame_tone'],check=True)
s='const toneCacheCode='+json.dumps(code)+';\n'+r'''
let toneCacheModule=null;
const toneState=Memory.alloc(3*1024*1024),toneLock=Memory.alloc(16),toneTags=Memory.alloc(8),toneBuffers=[],toneHooks=[];
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
const nameToTag=new NativeFunction(meta.getExportByName('_ZN10MiMetadata14getTagFromNameEPKcPj'),'int',['pointer','pointer']);
const names=['org.quic.camera.GammaData.OfflineGammaOutput','org.quic.camera.gtminfo.OfflineGTMInfo'];
for(let i=0;i<2;i++){const p=toneTags.add(i*4);p.writeU32(0xffffffff);if(nameToTag(Memory.allocUtf8String(names[i]),p)!==0||p.readU32()===0xffffffff)throw Error('Tone tag unavailable');}
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEj'),['uint','uint','int','uint','uint64','pointer'],['pointer','uint']);
const update=new NativeFunction(meta.getExportByName('_ZN10MiMetadata6updateEjPKhm'),'int',['pointer','uint','pointer','ulong']);
const native=Process.enumerateModules().find(m=>m.path==='/vendor/lib64/libcamera_metadata.so');if(!native)throw Error('Native metadata library');
toneCacheModule=new CModule(toneCacheCode,{state:toneState,lock:toneLock,tags:toneTags,find_entry:native.getExportByName('find_camera_metadata_ro_entry')});
if(new NativeFunction(toneCacheModule.state_size,'uint',[])()>3*1024*1024)throw Error('Tone cache capacity');
new NativeFunction(toneCacheModule.init,'void',[])();
const lookup=new NativeFunction(toneCacheModule.lookup,'uint',['uint64','uint','uint','pointer','uint']);
const counter=new NativeFunction(toneCacheModule.counter,'uint',['uint']);
const ctor=meta.getExportByName('_ZN10MiMetadataC2EPK15camera_metadata9OwnerShipb');if(!ctor.equals(meta.base.add(0xa2e0)))throw Error('Metadata constructor identity');
toneHooks.push(Interceptor.attach(ctor,{onEnter:toneCacheModule.capture}));
let repaired=0,attempts=0,errors=0;const installed=new Set();
const observer=Process.attachModuleObserver({onAdded(m){
 if(m.path!=='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so'||installed.has(m.base.toString()))return;installed.add(m.base.toString());
 for(const f of m.enumerateExports().filter(f=>f.type==='function'&&/GetGammaOutput|GetGTMTable/.test(f.name))){
  const which=f.name.includes('GetGammaOutput')?0:1,tag=toneTags.add(which*4).readU32();
  toneHooks.push(Interceptor.attach(f.address,{onEnter(args){this.report=null;if(++attempts>32)return;try{
   const metadata=args[1].readPointer(),old=find(metadata,tag);if(Number(old[4].toString())>0)return;
   const ts=find(metadata,0xe0010),focal=find(metadata,0x80002);
   if(ts[2]!==3||Number(ts[4].toString())!==1||ts[5].isNull()||focal[2]!==2||Number(focal[4].toString())!==1||focal[5].isNull()){send({event:'tone-frame-rejected',reason:'timestamp/focal absent',name:names[which]});return;}
   const timestamp=ts[5].readU64(),bits=focal[5].readU32(),buffer=Memory.alloc(5392),n=lookup(timestamp,bits,which,buffer,5392);
   this.report={event:'tone-frame-transfer',name:names[which],metadata:metadata.toString(),timestamp:timestamp.toString(),focal:focal[5].readFloat(),bytes:n};
   if(!n){this.report.missingOrAmbiguous=true;return;}
   toneBuffers.push(buffer);this.report.updateStatus=update(metadata,tag,buffer,n);const verified=find(metadata,tag);this.report.verified=verified[2]===0&&Number(verified[4].toString())===n;
   if(this.report.verified)repaired++;
  }catch(e){errors++;send({event:'tone-frame-error',error:String(e)});}},onLeave(r){if(this.report)send({...this.report,helperStatus:r.toInt32()});}}));
 }
}});
send({event:'tone-frame-trial-ready',scope:'original private M9/M3 helpers; actual timestamp+focal exact; missing tags only',maxHelperCalls:32,noSyntheticValues:true});
rpc.exports={stop(){observer.detach();toneHooks.forEach(h=>h.detach());Interceptor.flush();return {repaired,attempts,errors,cache:['cursor','stored','hits','misses','conflicts'].map((name,i)=>({name,value:counter(i)})),originalPayloadsOnly:true};}};
'''
p=out/'same-frame-tone-trial.js'
if args.aec_trial:
    # Native callback pointers do not retain CModule owners. Do not wrap either
    # script in an IIFE: its otherwise unused native owners can be collected.
    s=args.aec_trial.read_text()+'\nconst combinedAec=rpc.exports;\n'+s+'''\nconst combinedTone=rpc.exports;
rpc.exports={load(){return combinedAec.load();},async stop(){const aec=await combinedAec.stop();return {aec,tone:combinedTone.stop()};}};
'''
    p=out/'aec-tone-combined-trial.js'
p.write_text(s)
subprocess.run(['node','--check',str(p)],check=True)
print(p)
