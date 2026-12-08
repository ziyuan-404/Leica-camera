// Read-only original helper outputs. Both 16-byte copies are verified in the
// OS4.0.0.28 helper at 0x3bac8 and 0x3bdc4; do not interpret unknown fields.
const wbHooks=[],wbOwners=new Set(),wbCounts={};let wbErrors=0;
const wbHex=(p,n)=>Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');
const wbObserver=Process.attachModuleObserver({onAdded(m){
 if(m.path!=='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so'||wbOwners.has(m.base.toString()))return;
 wbOwners.add(m.base.toString());
 for(const [name,offset] of [['GetAWBFrameControl',0x3b818],['GetAWBCustomSnapshotWBInfo',0x3bb14]]){
  const rows=m.enumerateExports().filter(e=>e.type==='function'&&e.name.includes('QcomMetadataHelper')&&e.name.includes(name));
  if(rows.length!==1||!rows[0].address.equals(m.base.add(offset))||wbHex(rows[0].address,16)!=='3f2303d5ff4301d1fd7b02a9f65703a9')throw Error('Original WB helper identity');
  wbCounts[name]=0;
  wbHooks.push(Interceptor.attach(rows[0].address,{onEnter(a){this.out=null;if(++wbCounts[name]<=8&&!a[2].isNull())this.out=a[2];},onLeave(r){
   if(!this.out)return;
   try{const row={event:'snapshot-wb-output',name,status:r.toInt32()};
    if(row.status===0){row.hex=wbHex(this.out,16);if(name==='GetAWBFrameControl'){row.gains=[0,4,8].map(n=>this.out.add(n).readFloat());row.cct=this.out.add(12).readU32();}}
    send(row);
   }catch(e){wbErrors++;send({event:'snapshot-wb-error',error:String(e)});}
  }}));
 }
}});
send({event:'snapshot-wb-ready',readOnly:true});
rpc.exports={stop(){wbObserver.detach();wbHooks.forEach(h=>h.detach());Interceptor.flush();return {counts:wbCounts,errors:wbErrors,readOnly:true};}};
