#!/usr/bin/env python3
"""Generate a scoped trial from the pinned source helper and existing serializer."""
import hashlib,io,json,subprocess
from pathlib import Path
from elftools.elf.elffile import ELFFile
from check_legend_preview_original import elf
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent

def main():
 source=ROOT/'src/nezha28-native/odm/lib64/libmetadataHelper.so';im=elf(source)
 sha=hashlib.sha256(im[0]).hexdigest();assert sha=='06c396295d4e9f9e0078b4304f6a4f9c5ccd6979ee362f7b26ce4ac4139bbcc5'
 assert im[1]=='f104c12664f3260b6238fe1901654a59'
 obj=ELFFile(io.BytesIO(im[0]));entries=[]
 for kind,va in [('helperEntry',0x19f38),('findReturnInstruction',0x18648)]:
  seg=next(s for s in obj.iter_segments()if s['p_type']=='PT_LOAD'and s['p_vaddr']<=va and va+32<=s['p_vaddr']+s['p_filesz'])
  off=seg['p_offset']+va-seg['p_vaddr'];assert im[0][off:off+32]==im[4](va,32)
  e=dict(kind=kind,va=va,fileOffset=off,head=im[4](va,32).hex())
  if va==0x19f38:
   e['symbol']='_ZN10metahelper18metadataHelperBase14GetSmartAeInfoENSt3__110shared_ptrI10MiMetadataEEPN10MI_SMARTAE17SmartAEProcOutputE'
   assert dict(im[2])[e['symbol']]==va
  entries.append(e)
 assert im[4](0x18638,24).hex()=='e803009102000014e103042a39b60094ea2341a9e90315aa'
 assert im[4](0x1a204,12).hex()=='e00313aa82b181525faf0094'
 spec=dict(path='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so',sha256=sha,buildId=im[1],bytes=len(im[0]),entries=entries)
 serializer=(HERE/'smartae_output_abi.js').read_text();pure=serializer[serializer.index('const smartaeSourceSize='):serializer.index("if(typeof Process===")]
 template=(HERE/'trial_smartae_helper_bridge.js').read_text();assert template.count('/*PURE_UNPACK*/')==template.count('/*BRIDGE_SPEC*/null')==1
 out=ROOT.parents[1]/'work/stability210-20261015/smartae-helper-bridge-trial.js'
 out.write_text(template.replace('/*PURE_UNPACK*/',pure).replace('/*BRIDGE_SPEC*/null',json.dumps(spec,separators=(',',':'))))
 subprocess.run(['node','--check',str(out)],check=True)
 test=r"""const assert=require('assert'),b=require(process.argv[1]);
 const input=Uint8Array.from({length:3464},(_,i)=>(i*37)&255),before=input.slice();
 const result=b.smartaeUnpack(input);assert.equal(result.length,3468);assert.deepEqual(b.smartaePack(result),input);assert.deepEqual(input,before);assert.deepEqual(Array.from(result.slice(0x494,0x498)),[0,0,0,0]);
 assert.equal(b.bridgeAction(2169569324,0,3464),'expand');assert.equal(b.bridgeAction(2169569324,0,3468),'pass');
 for(const row of [[0,0,3464],[2169569324,1,3464],[2169569324,0,3463],[2169569324,0,3469]])assert.equal(b.bridgeAction(...row),'reject');
 assert.throws(()=>b.smartaeUnpack(new Uint8Array(3468)));assert.throws(()=>b.smartaeUnpack(new Uint8Array(3463)));
 const stacks=new Map(),outer={scratch:[input]},inner={scratch:[result]},parallel={scratch:[before]};b.enterScope(stacks,1,outer);b.enterScope(stacks,1,inner);b.enterScope(stacks,2,parallel);
 assert.throws(()=>b.leaveScope(stacks,1,outer));assert.strictEqual(stacks.get(1)[1],inner);b.leaveScope(stacks,1,inner);assert.equal(inner.scratch.length,0);assert.strictEqual(outer.scratch[0],input);assert.strictEqual(stacks.get(2)[0],parallel);b.leaveScope(stacks,1,outer);b.leaveScope(stacks,2,parallel);assert.equal(stacks.size,0);
 const nested=new Map();for(let i=0;i<32;i++)b.enterScope(nested,1,{scratch:[]});assert.throws(()=>b.enterScope(nested,1,{scratch:[]}));
 console.log('PASS serializer roundtrip, immutable input, scope/thread lifetime, nesting and negative bounds');"""
 subprocess.run(['node','-e',test,str(out)],check=True)
 out.with_suffix('.json').write_text(json.dumps(dict(trialOnly=True,spec=spec,serializerSha256=hashlib.sha256(pure.encode()).hexdigest(),serializerSource=str(HERE/'smartae_output_abi.js'),writes='Only helper internal returned stack descriptor +16 count and +24 data pointer; original metadata never modified.',risk='Source-only +0x494 word is restored as zero using existing smartaeUnpack convention; original nonzero word cannot be reconstructed. This is not padding: original RunAggregation copies CheckerResult+184 to output+1172 at source libmismartae.so 0x7287c/0x72890. Full strategy equivalence requires preserving its publisher value or proving all consumers ignore it.',tests='roundtrip, immutable input, tag/type/length negative cases, concurrent-thread scopes, reentrant lifetime and nesting bound'),indent=2)+'\n')
 print(out)
if __name__=='__main__':main()
