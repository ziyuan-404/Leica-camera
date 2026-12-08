'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const frozen=fs.readFileSync(path.resolve(__dirname,'../../evidence/leica-moment-nezha28/resume-20261008/app-single-v83.js'),'utf8');
const feature=frozen.slice(frozen.indexOf("'use strict';\n\n// Load with build_camera_feature_probe.py"),frozen.indexOf('const featureRpc=rpc.exports;'));
assert.ok(feature.includes('Java.scheduleOnMainThread'));
let check=fs.readFileSync(path.join(__dirname,'check_camera_feature_probe.js'),'utf8');
const old="const code = gateCode.split(marker)[0] + '\\n' + fs.readFileSync(path.join(__dirname, 'camera_feature_probe.js'), 'utf8');";
assert.equal(check.split(old).length,2);
const code=fs.readFileSync(path.join(__dirname,'camera_gate_probe.js'),'utf8').split("if (typeof Java === 'undefined' || !Java.available) {")[0]+"\nconst styleTrial={install(){}},legendTrial={install(){}};Java.scheduleOnMainThread=()=>{};\n"+feature+"\nJava.perform(()=>{try{install();}catch(error){send({event:'feature-rejected',reason:String(error)});}});";
check=check.replace(old,'const code = '+JSON.stringify(code)+';');
check+=`\n{const t=trial(),queued=[];t.context.Java.scheduleOnMainThread=cb=>queued.push(cb);
vm.runInContext('styleTrial.install=()=>send({event:"style-after-factory"})',t.context);
assert.equal(queued.length,0);const selected=t.Ze.h();assert.equal(selected.b3(),false);assert.equal(selected.c3(),true);
assert.equal(t.Hongkong.$new().b3(),true);assert.equal(queued.length,1);
assert.equal(t.events.some(e=>e.event==='style-after-factory'),false);queued.shift()();
assert.equal(t.events.at(-1).event,'style-after-factory');t.Ze.h();assert.equal(queued.length,0);}\n`;
new Function('require','__dirname',check)(require,__dirname);
assert.equal((frozen.match(/const featureRpc=rpc.exports;/g)||[]).length,1);
assert.equal((frozen.match(/const legendTrial=/g)||[]).length,1);
assert.ok(frozen.includes("if(![163,167,256,162,171,175].includes(mode))"));
console.log('PASS: actual combined feature; style queued once after first factory; M10R exclusion scoped; original-mode allowlist and single combined entry');

assert.ok(frozen.indexOf("Java.use('g2.a').g().b0(mode)")<frozen.indexOf('i8(Start.create(mode).setResetType(8))'));

assert.ok(!frozen.includes('installFullObserver'));
assert.ok(frozen.includes("version !== '680019600'"));
assert.ok(frozen.includes("Java.use('l9.h')"));
assert.ok(!frozen.includes("Java.use('j9.e')"));
const vm=require('node:vm'),context={Java:{cast:x=>x,use:()=>({})}};
vm.createContext(context);
vm.runInContext(frozen.slice(frozen.indexOf('function legendAdapterSnapshot'),frozen.indexOf('function installLegendLabels')),context);
function list(values=[]){return {values,size(){return this.values.length;},get(i){return this.values[i];},add(item){this.values.push(item);}};}
const previous=list(['M3','M10R','M9'].map(r=>({r:{value:r}}))),ArrayList={$new:()=>list()};
for(const [selected,expected] of [[0,0],[1,1],[2,1]]){
 const snapshot=context.legendAdapterSnapshot(previous,selected,ArrayList,{});
 assert.equal(snapshot.selected,expected);
 assert.deepEqual(snapshot.items.values.map(x=>x.r.value),['M3','M9']);
 assert.equal(snapshot.items.get(0),previous.get(0));assert.equal(snapshot.items.get(1),previous.get(2));
 previous.values.push({r:{value:'temporary'}});assert.equal(snapshot.items.size(),2);previous.values.pop();
}
assert.deepEqual(previous.values.map(x=>x.r.value),['M3','M10R','M9']);
assert.throws(()=>context.legendAdapterSnapshot(previous,-1,ArrayList,{}),/Invalid Legend/);
assert.throws(()=>context.legendAdapterSnapshot(list([{r:{value:'unknown'}}]),0,ArrayList,{}),/Unexpected Legend/);
assert.equal(context.legendAdapterSnapshot(list([previous.get(0),previous.get(2)]),1,ArrayList,{}).selected,1);
assert.ok(frozen.includes("return mode === 167 && facing === 0 && variant === 0"));
assert.ok(!frozen.includes("Java.use('r2.C').Q"));
assert.ok(frozen.includes("getResourcePackageName(id))==='com.android.camera'"));
console.log('PASS: constructor snapshots isolate RecyclerView list; M3/M9 identity and selection preserved; unexpected source shapes rejected; ordinary photo eligibility unchanged');
