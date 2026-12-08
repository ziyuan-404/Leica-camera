'use strict';
const assert=require('assert'),fs=require('fs'),path=require('path'),crypto=require('crypto');
const here=__dirname,name='observe_legend_preview_ranges_trial.js';
const api=require('./'+name),cases=[];
function test(name,run){run();cases.push(name);}
class P{constructor(n){this.n=BigInt(n);}add(n){return new P(this.n+BigInt(n));}compare(p){return this.n<p.n?-1:this.n>p.n?1:0;}}
const range=(a,b,protection='r-x')=>({base:new P(a),size:b-a,protection});
function lookup(rows,calls){return p=>{calls.push(Number(p.n));return rows.find(r=>p.compare(r.base)>=0&&p.compare(r.base.add(r.size))<0)||null;};}
test('actual V2 adjacent RX split covers the exact unchanged364B span',()=>{
  const calls=[];assert(api.spanCovered(new P(0x10f28),364,lookup([range(0xc000,0x11000),range(0x11000,0x12000)],calls)));
  assert.deepEqual(calls,[0x10f28,0x11000]);
});
test('single range and exact end are accepted without next-page lookup',()=>{
  for(const n of [0,1,16,0x100]){const calls=[];assert(api.spanCovered(new P(0x1f00),n,lookup([range(0x1000,0x2000)],calls)));assert.deepEqual(calls,[0x1f00]);}
});
test('unmapped gap rejects instead of skipping to a later readable range',()=>{
  assert.throws(()=>api.spanCovered(new P(0x10f28),364,lookup([range(0xc000,0x11000),range(0x11001,0x12000)],[])),/Unreadable/);
});
test('unreadable continuation and lookup exceptions reject',()=>{
  assert.throws(()=>api.spanCovered(new P(0x10f28),364,lookup([range(0xc000,0x11000),range(0x11000,0x12000,'--x')],[])),/Unreadable/);
  assert.throws(()=>api.spanCovered(new P(1),1,()=>{throw new Error('query failure');}),/query failure/);
});
test('eight ranges are bounded; ninth is never queried',()=>{
  const rows=Array.from({length:9},(_,i)=>range(i,i+1)),calls=[];
  assert(api.spanCovered(new P(0),8,lookup(rows,calls)));assert.equal(calls.length,8);
  calls.length=0;assert.throws(()=>api.spanCovered(new P(0),9,lookup(rows,calls)),/range bound/);assert.equal(calls.length,8);
});
test('malformed or overflowing range and input sizes reject',()=>{
  for(const n of [-1,4097,NaN,1.5])assert.throws(()=>api.spanCovered(new P(1),n,()=>null),/Read size/);
  for(const size of [0,-1,NaN,Infinity,Number.MAX_SAFE_INTEGER+1])assert.throws(()=>api.spanCovered(new P(1),1,()=>({base:new P(0),size,protection:'r-x'})),/Unreadable/);
  assert.throws(()=>api.spanCovered(new P(1),1,()=>range(2,10)),/Unreadable/);
});
test('inverse source proves all guards, tagged reads, native hooks and algorithm untouched',()=>{
  const source=fs.readFileSync(path.join(here,name),'utf8'),baseline=fs.readFileSync(path.join(here,'observe_legend_preview_original_trial.js'),'utf8');
  const begin=source.indexOf('// A prior whole-entry hook may split'),end=source.indexOf("if(typeof Process==='undefined')",begin);
  assert(begin>=0&&end>begin);
  const restored=(source.slice(0,begin)+source.slice(end))
    .replace(',spanCovered:legendPreviewSpanCovered','')
    .replace('    legendPreviewSpanCovered(address,n,p=>Process.findRangeByAddress(p));',"    const range=Process.findRangeByAddress(address);\n    if(!range||!range.protection.includes('r')||address.compare(range.base)<0||address.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');");
  assert.equal(restored,baseline);assert(source.includes('return p; // Actual reads preserve the allocation tag.'));
  assert.deepEqual(api.spec,require('./observe_legend_preview_original_trial.js').spec);
});
// Reuse all nine existing behavior/ownership tests against this exact candidate.
const originalCheck=fs.readFileSync(path.join(here,'check_legend_preview_original.js'),'utf8')
  .replaceAll('observe_legend_preview_original_trial.js',name)
  .replace(/^fs\.writeFileSync\(.*\);$/m,'')
  .replace('console.log(JSON.stringify(result));','return result;');
const original=new Function('require','__dirname',originalCheck)(require,here);
assert(original.passed&&original.cases.length===9);
const result={passed:true,hostOnly:true,nativeExecuted:false,cases,originalBehaviorCases:original.cases,exactInverse:true,
  sourceSha256:crypto.createHash('sha256').update(fs.readFileSync(path.join(here,name))).digest('hex'),
  limits:['Current contiguous readable ranges do not eliminate concurrent unmapping.','Original full BuildID/heads/V2 hash are unchanged; only range coverage admits adjacent readable mappings.']};
fs.writeFileSync(path.resolve(here,'../../evidence/leica-moment-nezha28/preview-readable-ranges-host-check.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result));
