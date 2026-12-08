'use strict';
// Exercise the actual identity reader against original and tag-patched ELF bytes.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(path.join(__dirname,'observe_lens_contract_customization_trial.js'),'utf8');
const spec=vm.runInNewContext('('+source.match(/const lensCustomizationSpec=(\{[\s\S]*?\n\});/)[1]+')');
const evidence=path.join(__dirname,'../../evidence/leica-moment-nezha28/phone-integration');
function readIdentity(bytes,modulePath){
 const base=0x100000n;
 class P{
  constructor(value){this.v=BigInt(value instanceof P?value.v:value);}
  add(value){return new P(this.v+BigInt(value));}and(value){return new P(this.v&new P(value).v);}
  isNull(){return this.v===0n;}compare(value){const n=new P(value).v;return this.v<n?-1:this.v>n?1:0;}
  offset(){return Number(this.v-base);}readU8(){return bytes.readUInt8(this.offset());}
  readU16(){return bytes.readUInt16LE(this.offset());}readU32(){return bytes.readUInt32LE(this.offset());}
  readU64(){return bytes.readBigUInt64LE(this.offset());}
  readByteArray(n){return Uint8Array.from(bytes.subarray(this.offset(),this.offset()+n)).buffer;}
 }
 const context={lensCustomizationSpec:spec,ptr:n=>new P(n),Uint8Array,
  Process:{findRangeByAddress(p){return p.v>=base&&p.v<base+BigInt(bytes.length)?{base:new P(base),size:bytes.length,protection:'r--'}:null;}}};
 vm.createContext(context);
 vm.runInContext(source.slice(source.indexOf('function lensContractCheck'),source.indexOf('const customizationModules=')),context);
 return context.lensContractBuildId({base:new P(base),size:bytes.length,path:modulePath});
}
for(const name of ['target-com.qti.chi.override.so','chi-legend-tags.so'])assert.strictEqual(readIdentity(fs.readFileSync(path.join(evidence,name)),spec.override.path),spec.override.buildId);
const patched=fs.readFileSync(path.join(evidence,'chi-legend-tags.so'));
for(const offset of [64+5*56+16,0x308]){const wrong=Buffer.from(patched);wrong[offset]^=1;assert.throws(()=>readIdentity(wrong,spec.override.path),/Build ID absent/);}
assert.throws(()=>readIdentity(patched,'/unverified/com.qti.chi.override.so'),/Build ID absent/);
console.log(JSON.stringify({passed:true,cases:5,originalAndExactTagPatchAccepted:true,changedSegmentNoteOrPathRejected:true}));
