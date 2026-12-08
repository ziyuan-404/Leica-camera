'use strict';
const hooks=[], counts={};
function emit(event, value) {counts[event]=(counts[event]||0)+1;if(counts[event]<=12)send({event,count:counts[event],...value});}
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
hooks.push(Interceptor.attach(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),{
 onEnter(args){this.key=args[1].readCString();this.out=this.context.x8;},
 onLeave(){if(!/legendMode/.test(this.key))return;try{const n=this.out.add(16).readU64().toNumber();const p=this.out.add(24).readPointer();emit('legend-metadata',{key:this.key,itemCount:n,value:n===1&&!p.isNull()?p.readU8():null});}catch(e){send({event:'read-error',error:String(e)});}}
}));
const plugin=Process.getModuleByName('com.xiaomi.plugin.mileicafilter.so');
for(const symbol of plugin.enumerateExports().filter(e=>e.type==='function'&&(/9isEnabled|14processRequest|10initialize/.test(e.name)))){
 hooks.push(Interceptor.attach(symbol.address,{
  onEnter(args){this.self=args[0];},
  onLeave(result){emit(symbol.name,{result:result.toInt32(),legendMode:this.self.add(0x26).readU8()});}
 }));
}
send({event:'ready',pid:Process.id,plugin:plugin.path,hooks:hooks.length});
rpc.exports={stop(){for(const h of hooks)h.detach();return counts;}};
