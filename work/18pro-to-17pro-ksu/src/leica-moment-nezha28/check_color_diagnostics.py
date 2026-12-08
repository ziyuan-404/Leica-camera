"""Check frozen ABI, lazy observer, fail-open rejection and bounded metadata logging."""
from pathlib import Path
import json,re,subprocess
p=Path(__file__).with_name('color_diagnostics.js');s=p.read_text()
from prepare_isolated_v84 import identity
sdk=Path(__file__).resolve().parents[2]/'src/nezha28-native/odm/lib64/libmialgo_rawembedder.so'
_,row,_,_,read=identity(sdk)
assert row['buildId']=='4f4ff6a1e55fa6c8ab7daa69472929b98d0dfe6f'
for a,h in re.findall(r"\[0x([a-f0-9]+),'([a-f0-9]{32})'\]",s):
 assert read(int(a,16),16).hex()==h
 assert sdk.read_bytes()[int(a,16):int(a,16)+16].hex()==h
session=p.with_name('ksu_session.sh').read_text()
assert session.index('stage=raw-cfa') < session.index('COLOR_DIAGNOSTICS_UNAVAILABLE')
assert "new File(path,'rb')" in s
assert not re.search(r'\.write\w*\(|Memory\.write|Memory\.patchCode|NativeFunction\(cm',s)
subprocess.run(['node','--check',str(p)],check=True)
fixture=r'''
const vm=require('vm'),assert=require('assert'),fs=require('fs');
const logs=[],hooks=[],heads={0x477ec:'fc6fbaa9fa6701a9f85f02a9f65703a9',0x4b4d0:'e80f19fcfc6f01a9fa6702a9f85f03a9',0x44450:'fc0f1af8fa6701a9f85f02a9f65703a9'};
let observer,valid=true;
const base={add(a){return {readByteArray(){return Buffer.from(heads[a],'hex')}}}};
const context={Process:{id:7,getCurrentThreadId(){return 8},enumerateModules(){return []},attachModuleObserver(o){observer=o;return {}}},Module:{getGlobalExportByName(){return 1}},File:function(){let pos;this.seek=a=>pos=a;this.readBytes=()=>Buffer.from(heads[pos],'hex');this.close=()=>{}},Memory:{allocUtf8String(x){return x},scanSync(){return valid?[{}]:[]}},NativeFunction:function(){return function(l,t,s){logs.push(JSON.parse(s))}},Interceptor:{attach(p,c){hooks.push(c);return {}}},send(){},Date,Map,Uint8Array};
vm.createContext(context);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
assert.equal(hooks.length,0);observer.onAdded({path:'unrelated',base});assert.equal(hooks.length,0);
observer.onAdded({path:'/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_rawembedder.so',base});assert.equal(hooks.length,3);
const profile={add(o){return {readS32(){return ({8:4096,12:3072,24:1,28:0,0x2ae8:0})[o]}}}};
const run={toString(){return 'run'},add(o){return {readS32(){if(o>=0x404&&o<0x414)return 1024;if(o>=0x414&&o<0x424)return 16383;return ({0x454:0,0x444:4096,0x440:3072,0x400:4096})[o]},readPointer(){return {isNull(){return true}}}}}};
const call={};hooks[0].onEnter.call(call,[run,null,null,profile]);hooks[0].onLeave.call(call,{toInt32(){return 0}});hooks[1].onEnter([run]);
const row=logs.find(e=>e.event==='COLOR_RAW_RUN');assert(row);assert.equal(row.profile.sensorType,1);assert.equal(row.physicalBayer,0);assert.equal(row.width,4096);assert.deepEqual(row.black,[1024,1024,1024,1024]);
for(let i=0;i<400;i++)hooks[1].onEnter([{add(){throw Error('invalid fixture')}}]);
assert.equal(logs.length,240);assert(logs.some(e=>e.event==='COLOR_RAW_UNAVAILABLE'));
console.log('PASS: lazy, exact-owner, bounded, metadata-only observer; read faults handled');
'''
subprocess.run(['node','-e',fixture,str(p)],check=True)
