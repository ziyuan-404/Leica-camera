#!/usr/bin/env python3
"""Build a standalone trial preserving the original dropped SmartAE word."""
import hashlib,io,json,subprocess,tarfile,tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from check_legend_preview_original import elf
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT.parents[1]/'work/stability210-20261015'

def once(text,old,new):
 assert text.count(old)==1,(old[:100],text.count(old))
 return text.replace(old,new)

def identity(path,phone,points,sha,bid):
 im=elf(path);assert hashlib.sha256(im[0]).hexdigest()==sha and im[1]==bid
 obj=ELFFile(io.BytesIO(im[0]));entries=[]
 for kind,va,symbol in points:
  seg=next(s for s in obj.iter_segments()if s['p_type']=='PT_LOAD'and s['p_vaddr']<=va and va+32<=s['p_vaddr']+s['p_filesz'])
  e=dict(kind=kind,va=va,fileOffset=seg['p_offset']+va-seg['p_vaddr'],head=im[4](va,32).hex())
  if symbol:assert dict(im[2])[symbol]==va;e['symbol']=symbol
  entries.append(e)
 return dict(path=phone,sha256=sha,buildId=bid,bytes=len(im[0]),entries=entries)

def main():
 helper=identity(ROOT/'src/nezha28-native/odm/lib64/libmetadataHelper.so','/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so',[('helperEntry',0x19f38,'_ZN10metahelper18metadataHelperBase14GetSmartAeInfoENSt3__110shared_ptrI10MiMetadataEEPN10MI_SMARTAE17SmartAEProcOutputE'),('findReturnInstruction',0x18648,None)],'06c396295d4e9f9e0078b4304f6a4f9c5ccd6979ee362f7b26ce4ac4139bbcc5','f104c12664f3260b6238fe1901654a59')
 asd=identity(ROOT/'src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so','/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so',[('previewBeforeSerialization',0x7c814,None),('sourceSnapshotDecision',0x82808,'ASD_GetSnapShotDecide')],'f44f000df10b3dd881ea2cdf3b9f4a8fa49501d990babb110ea49574dda6e18c','8085dd2a77246b371f2c457983fb2fcc')
 im=elf(ROOT/'src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so');assert im[4](0x7c80c,16).hex()=='88ab97526202088b83b18152668d0094';assert im[4](0x82850,12).hex()=='f703032af80302aa46720094'
 with tarfile.open(ROOT/'evidence/leica-moment-nezha28/resume-20261010/ksu210/module/payload.tar') as payload, tempfile.NamedTemporaryFile(suffix='.so') as source_file:
  source_file.write(payload.extractfile('data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmismartae.so').read());source_file.flush()
  body=identity(Path(source_file.name),'/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmismartae.so',[('sourceSnapshotBody',0x6be68,None),('sourceFullOutputClear',0x6bf7c,None),('sourceSnapshotAggregationCall',0x6c494,None),('sourceAggregationBody',0x72718,None),('sourceDynamicWordWrite',0x7287c,None)],'ff08e7f4e46af7d5e6a388aa50087f6666786c1f3e48e3b947b2a8230a6f8b0a','26374d54269a8ab00804dfd2957dcbd0255a6178')
 text=(HERE/'trial_smartae_helper_bridge.js').read_text()
 serializer=(HERE/'smartae_output_abi.js').read_text();pure=serializer[serializer.index('const smartaeSourceSize='):serializer.index("if(typeof Process===")]
 sidecar=(HERE/'smartae_preserve_sidecar.js').read_text()
 text=once(text,'/*PURE_UNPACK*/',pure+'\n'+sidecar)
 text=once(text,'/*BRIDGE_SPEC*/null',json.dumps(helper,separators=(',',':')))
 text=once(text,'module.exports={smartaeUnpack,smartaePack,bridgeAction,enterScope,leaveScope};','module.exports={smartaeUnpack,smartaePack,bridgeAction,enterScope,leaveScope,createSmartaeSidecar,smartaeSourceWord,smartaeUnpackPreserved};')
 text=once(text,'const states=new Map(),hooks=[];','const states=new Map(),hooks=[],sidecar=createSmartaeSidecar();let producerActive=0;')
 text=once(text,'converted:0,already3468:0','converted:0,notFixed:0,producerErrors:0,already3468:0')
 text=once(text,"const logTag=Memory.allocUtf8String('LeicaSmartAeBridge')","const logTag=Memory.allocUtf8String('LeicaSmartAePreserve')")
 producer=r'''
 const bodySpec=BODY_SPEC,bodyMatches=Process.enumerateModules().filter(m=>m.path===bodySpec.path);if(bodyMatches.length!==1)throw Error('exact source SmartAE body path/singleton');const body=bodyMatches[0],bf=new File(body.path,'rb');let bb;try{bb=bf.readBytes(bodySpec.bytes+1);}finally{bf.close();}if(bb.byteLength!==bodySpec.bytes||Checksum.compute('sha256',bb)!==bodySpec.sha256||Memory.scanSync(body.base,0x1000,bodySpec.buildId.match(/../g).join(' ')).length!==1)throw Error('original source SmartAE body identity');for(const e of bodySpec.entries){if(hex(bb.slice(e.fileOffset,e.fileOffset+32))!==e.head)throw Error('source SmartAE frozen body guard');attestations.push({kind:e.kind,fileHead:e.head,liveHead:hex(span(body.base.add(e.va),32).readByteArray(32))});}
 const producerSpec=PRODUCER_SPEC;
 const producers=Process.enumerateModules().filter(m=>m.path===producerSpec.path);if(producers.length!==1)throw Error('exact source ASD path/singleton');
 const producer=producers[0],pf=new File(producer.path,'rb');let pb;try{pb=pf.readBytes(producerSpec.bytes+1);}finally{pf.close();}
 if(pb.byteLength!==producerSpec.bytes||Checksum.compute('sha256',pb)!==producerSpec.sha256||Memory.scanSync(producer.base,0x1000,producerSpec.buildId.match(/../g).join(' ')).length!==1)throw Error('original source ASD identity');
 for(const e of producerSpec.entries){if((e.symbol&&!producer.getExportByName(e.symbol).equals(producer.base.add(e.va)))||hex(pb.slice(e.fileOffset,e.fileOffset+32))!==e.head)throw Error('source ASD frozen entry');attestations.push({kind:e.kind,fileHead:e.head,liveHead:hex(span(producer.base.add(e.va),32).readByteArray(32))});}
 function hash(bytes){return Checksum.compute('sha256',bytes.buffer);}
 function publish(p,kind){const full=new Uint8Array(span(p,3468).readByteArray(3468)),word=smartaeSourceWord(full),key=hash(smartaePack(full));if(!sidecar.put(key,word,kind,Date.now())){stats.notFixed++;reject('notFixed:sidecar capacity; publication not retained');}}
'''.replace('PRODUCER_SPEC',json.dumps(asd,separators=(',',':'))).replace('BODY_SPEC',json.dumps(body,separators=(',',':')))
 text=once(text,' function reject(reason)',producer+'\n function reject(reason)')
 text=once(text,'  hooks.push(Interceptor.attach(helper.base.add(0x19f38),{',r'''  hooks.push(Interceptor.attach(producer.base.add(0x7c814),{onEnter(){if(stats.stopped)return;try{publish(this.context.x2,'preview');}catch(error){stats.producerErrors++;stats.errors++;emit({event:'smartae-preserve-producer-error',kind:'preview',error:String(error)});}}}));
  hooks.push(Interceptor.attach(producer.base.add(0x82808),{onEnter(args){if(stats.stopped)return;this.output=args[2];this.entered=true;producerActive++;},onLeave(ret){if(!this.entered)return;try{if(!stats.stopped&&ret.toInt32()!==0)publish(this.output,'snapshot');}catch(error){stats.producerErrors++;stats.errors++;emit({event:'smartae-preserve-producer-error',kind:'snapshot',error:String(error)});}finally{producerActive--;}}}));
  hooks.push(Interceptor.attach(helper.base.add(0x19f38),{''')
 text=once(text,"const scratch=Memory.alloc(3468);scratch.writeByteArray(smartaeUnpack(original));",r'''const hit=sidecar.get(hash(original),Date.now());
    if(!hit.ok){stats.notFixed++;reject('notFixed:'+hit.reason);return;}
    const expanded=smartaeUnpackPreserved(original,hit.word),repackedMatchesInput=hash(smartaePack(expanded))===hash(original);if(!repackedMatchesInput)throw Error('repacked payload identity');
    const scratch=Memory.alloc(3468);scratch.writeByteArray(expanded);''')
 text=once(text,"if(action==='reject'){reject('tag/type/count '+[tag,type,count].join('/'));return;}","if(action==='reject'){stats.notFixed++;reject('notFixed:tag/type/count '+[tag,type,count].join('/'));return;}")
 text=once(text,"sourceOnlyInsertedWord:0});", "sourceOnlyRestoredWord:hit.word,sourceOnlyRestoredHex:hit.word.toString(16).padStart(8,'0'),producerKinds:hit.producerKinds,producerAgeMs:hit.ageMs,repackedMatchesInput});")
 text=once(text,"event:'smartae-helper-local-expanded'","event:'smartae-helper-original-word-restored'")
 text=once(text,"stats(){return {...stats,threadScopes:states.size,hooks:hooks.length,attestations};}","stats(){return {...stats,producerActive,sidecar:sidecar.stats(),threadScopes:states.size,hooks:hooks.length,attestations};}")
 text=once(text,'stats.active&&i<200','(stats.active||producerActive)&&i<200')
 text=once(text,'if(stats.active)return {...stats,requiresRemainLoaded:true};','if(stats.active||producerActive)return {...stats,producerActive,sidecar:sidecar.stats(),requiresRemainLoaded:true};')
 text=once(text,'states.clear();stats.fullyDetached=true;return {...stats,threadScopes:states.size};','states.clear();stats.fullyDetached=true;const cacheStats=sidecar.stats();sidecar.clear();return {...stats,producerActive,sidecar:cacheStats,threadScopes:states.size};')
 text=once(text,'onlyReturnedLocalDescriptorChanged:true','onlyReturnedLocalDescriptorChanged:true,snapshotInputUnchanged:true')
 text=once(text,'sourceOnlyInsertedWord:0,attestations','preservesOriginalSourceWord:true,missAction:"notFixed; original route unchanged",sidecar:sidecar.stats(),attestations')
 out=OUT/'smartae-preserve-bridge-trial.js';out.write_text(text)
 subprocess.run(['node','--check',str(out)],check=True)
 test=r"""const assert=require('assert'),b=require(process.argv[1]),key='a'.repeat(64),key2='b'.repeat(64),key3='c'.repeat(64);
 const raw=Uint8Array.from({length:3468},(_,i)=>(i*37)&255),word=b.smartaeSourceWord(raw),packed=b.smartaePack(raw),before=packed.slice();assert.deepEqual(b.smartaeUnpackPreserved(packed,word),raw);assert.deepEqual(packed,before);assert.notEqual(word,0);
 const cache=b.createSmartaeSidecar(2,100);cache.put(key,word,'preview',1);assert.equal(cache.get(key,2).word,word);cache.put(key,word,'snapshot',3);assert.deepEqual(cache.get(key,4).producerKinds,['preview','snapshot']);cache.put(key,(word^1)>>>0,'snapshot',5);assert.equal(cache.get(key,6).ok,false);cache.put(key,word,'preview',7);assert.equal(cache.get(key,8).ok,false);assert.equal(cache.stats().conflicts,1);assert.equal(cache.get(key,107).ok,false);cache.put(key,word,'snapshot',108);assert.equal(cache.get(key,109).ok,true);
 cache.put(key2,1,'preview',110);assert.equal(cache.put(key3,2,'preview',111),false);assert.equal(cache.get(key,112).ok,true);assert.equal(cache.stats().capacityRejected,1);assert.equal(cache.get('f'.repeat(64),113).ok,false);assert.equal(cache.get(key2,1).ok,false);assert.equal(cache.stats().clockResets,1);
 assert.equal(cache.put('d'.repeat(64),1,'preview',2),true);cache.put('d'.repeat(64),2,'snapshot',3);assert.equal(cache.get('d'.repeat(64),4).reason,'conflicting-source-words');assert.equal(cache.put('e'.repeat(64),3,'preview',5),true);assert.equal(cache.put('f'.repeat(64),4,'preview',6),false);assert.equal(cache.get('d'.repeat(64),7).reason,'conflicting-source-words');
 for(const args of [[0,1],[65537,1],[1,900001]])assert.throws(()=>b.createSmartaeSidecar(...args));assert.throws(()=>cache.put(key,0,'guessed',1));assert.throws(()=>b.smartaeUnpackPreserved(packed,-1));assert.throws(()=>b.smartaeUnpackPreserved(new Uint8Array(3463),word));
 assert.equal(b.bridgeAction(2169569324,0,3464),'expand');assert.equal(b.bridgeAction(2169569324,0,3468),'pass');for(const v of [[0,0,3464],[2169569324,1,3464],[2169569324,0,3463]])assert.equal(b.bridgeAction(...v),'reject');
 const stacks=new Map(),outer={scratch:[raw]},inner={scratch:[packed]},other={scratch:[before]};b.enterScope(stacks,1,outer);b.enterScope(stacks,1,inner);b.enterScope(stacks,2,other);assert.throws(()=>b.leaveScope(stacks,1,outer));b.leaveScope(stacks,1,inner);assert.equal(inner.scratch.length,0);assert.equal(outer.scratch.length,1);assert.equal(other.scratch.length,1);b.leaveScope(stacks,1,outer);b.leaveScope(stacks,2,other);assert.equal(stacks.size,0);
 console.log('PASS preserving nonzero original word, immutable bytes, producer merge/conflict poison, TTL/capacity refusal/clock bounds, miss rejection, tag/type/count negatives and scope lifetime');"""
 subprocess.run(['node','-e',test,str(out)],check=True)
 out.with_suffix('.json').write_text(json.dumps(dict(trialOnly=True,helper=helper,producer=asd,sourceBody=body,cache=dict(capacity=65536,ttlMs=900000,key='SHA256 of exact original smartaePack(fullsource3468)',value='Original source-only uint32 at0x494; producer kinds; publication time',conflict='poison key until TTL expiry',miss='notFixed and no descriptor change'),writes='Only scoped helper returned stack descriptor; source snapshot input and global metadata unchanged',snapshot='Successful source snapshot return publishes original newly generated full3468 output; normal path memset3468 then RunAggregation writes1172; factory900b/c paths copy full3468 template',tests='nonzero source word exact roundtrip, immutable bytes, two producer merge, conflict, TTL, capacity, clock reset, unknown miss, bounds and nested/thread scratch lifecycle'),indent=2)+'\n')
 print(out)
if __name__=='__main__':main()
