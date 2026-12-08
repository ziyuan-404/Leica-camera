'use strict';
const assert=require('assert'),fs=require('fs'),vm=require('vm');
const code=fs.readFileSync(__dirname+'/isolated_plugin_factory_trial.js','utf8');
const context={send(){},rpc:{exports:{}}};vm.createContext(context);
vm.runInContext(code+'\nglobalThis.choose=privateFactoryChoice;',context);
const choose=context.choose,filter='com.xiaomi.plugin.mileicafilter';
for(const type of [0,1])for(const legend of [1,2])
 assert.equal(choose({type,operation:0x8001,module:256,legend},filter),filter+'.nezha28');
for(const type of [0,1])assert.equal(choose({type,operation:0x9008,module:167,legend:0},filter),filter+'.hongkong');
for(const module of [163,162,171,175,166,180,256,167])for(const operation of [0,0x8001,0x9008])
 for(const type of [0,1,2])for(const legend of [0,1,2,3]){
  const expected=[0,1].includes(type)&&((module===256&&operation===0x8001&&[1,2].includes(legend))||(module===167&&operation===0x9008));
  assert.equal(choose({type,operation,module,legend},filter)!==null,expected);
 }
assert.equal(choose(null,filter),null);
assert.equal(choose({type:0,operation:0x9008,module:167},'com.xiaomi.plugin.offcamjpeg'),null);
assert.equal(choose({type:0,operation:0x8001,module:256,legend:2},'com.xiaomi.plugin.other'),null);
console.log('private factory scope: 297 combinations passed; ordinary modes unchanged');
