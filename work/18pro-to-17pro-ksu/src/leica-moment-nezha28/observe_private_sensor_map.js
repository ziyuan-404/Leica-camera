const privateFactoryRetained=[];
function privateFactoryHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
function privateFactoryId(m){
 const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw Error('ELF64 LE');
 const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
 if(off>4096||size!==56||count>32)throw Error('ELF headers bound');
 for(let i=0;i<count;i++){
  const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw Error('ELF note bound');
  for(let j=0;j+12<=n;){
   const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw Error('ELF malformed note');
   if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return privateFactoryHex(p.add(16),d);
   j+=next;
  }
 }
 throw Error('Build ID absent');
}
function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}


const candidates=Process.enumerateModules().filter(m=>m.path.startsWith('/data/vendor/camera/leica-moment-nezha28/raw-original-100/')&&m.name==='libcom.xiaomi.debug.so');if(candidates.length!==1)throw Error('private parser count');
const m=privateFactoryModule(candidates[0].path,'13e90fec51f16a33f5369c7ebef5ef7b');
const guard=m.base.add(0x6c270).readU8(),parserGuard=m.base.add(0x6c188).readU8();
const rows=[],seen=new Set();
function visit(n){if(n.isNull())return;if(seen.has(n.toString())||seen.size>64)throw Error('tree bound');seen.add(n.toString());visit(n.readPointer());const begin=n.add(0x28).readPointer(),end=n.add(0x30).readPointer(),size=end.sub(begin).toUInt32();if(size>104*64||size%104)throw Error('vector bound '+size);rows.push({key:n.add(0x20).readS32(),records:Array.from({length:size/104},(_,i)=>({mode:begin.add(i*104).readS32(),bayer:begin.add(i*104+24).readS32(),bayer2:begin.add(i*104+28).readS32()}))});visit(n.add(8).readPointer());}
if(guard&1)visit(m.base.add(0x6c278+0x50).readPointer());
else if(parserGuard&1){
 const map=Memory.alloc(24);map.writeByteArray(new Uint8Array(24));map.writePointer(map.add(8));privateFactoryRetained.push(map);
 const getMap=m.getExportByName('_ZN7midebug15MiPraseSettings39getAispSensorModeInfoMapFromSettingInfoEPNSt3__13mapIjNS1_6vectorINS_18AispSensorModeInfoENS1_9allocatorIS4_EEEENS1_4lessIjEENS5_INS1_4pairIKjS7_EEEEEE');
 const ok=new NativeFunction(getMap,'bool',['pointer','pointer'])(m.base.add(0x6c190),map);if(!ok)throw Error('parsed sensor map unavailable');visit(map.add(8).readPointer());
}

send({event:'readonly-private-sensor-map',guard,parserGuard,config:m.base.add(68901).readCString(),rows});
rpc.exports={stop(){return {configUnchanged:true,rows:rows.length};}};
