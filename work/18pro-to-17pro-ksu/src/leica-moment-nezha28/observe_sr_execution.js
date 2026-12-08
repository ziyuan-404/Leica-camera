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



const hooks=[],counts={};
for(const file of ['libmialgo_hdsr_sr.so','libmialgo_rawembedder.so']){
 const m=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/'+file);if(!m)throw Error('missing '+file);
 for(const name of ['MialgoInit','MialgoAddFrame','MialgoRun','MialgoUnit']){
  const p=m.findExportByName(name);if(!p)throw Error('missing '+file+name);
  hooks.push(Interceptor.attach(p,{onEnter(args){this.t=Date.now();},onLeave(ret){const key=file+':'+name;counts[key]=(counts[key]||0)+1;send({event:'original-raw-return',file,name,result:ret.toInt32(),ms:Date.now()-this.t});}}));
 }
}
const p=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libaispalgoprocessor.so');
hooks.push(Interceptor.attach(p.base.add(0x4771c),{onEnter(args){this.expected=args[1].add(0x51d4).readS32();this.actual=args[1].add(0x5f38).readS32();},onLeave(ret){send({event:'original-check-return',expected:this.expected,actual:this.actual,result:ret.toInt32()});}}));
rpc.exports={stop(){for(const h of hooks)h.detach();return {counts,algorithmChanged:false};}};
