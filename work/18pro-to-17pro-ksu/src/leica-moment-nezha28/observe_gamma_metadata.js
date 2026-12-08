'use strict';
// Observe real AISP lookups; do not create metadata or replace tone curves.
function wanted(name) { return /gamma|gtm|previewAeRatio/i.test(name); }
function entryBytes(type, count) {
  if (type === 6 || count === 0) return 0;
  if (!Number.isSafeInteger(count) || count < 0 || count > 1048576 || type < 0 || type > 5) throw Error('Metadata bounds');
  return count * [1,4,4,8,8,8][type];
}
if (typeof Process === 'undefined') {
  const assert = require('assert');
  assert(wanted('org.quic.camera.GammaData.OfflineGammaOutput'));
  assert(wanted('previewAeRatio') && !wanted('legendMode'));
  assert.equal(entryBytes(2, 256), 1024);
  assert.equal(entryBytes(6, 0), 0);
  assert.throws(() => entryBytes(2, -1));
  console.log('gamma metadata observer checks passed');
} else {
  const meta = Process.getModuleByName('libcom.xiaomi.metadatautils.so');
  const address = meta.getExportByName('_ZNK10MiMetadata4findEPKc');
  const hex = (p,n) => Array.from(new Uint8Array(p.readByteArray(n)), b=>b.toString(16).padStart(2,'0')).join('');
  if (meta.path !== '/odm/lib64/libcom.xiaomi.metadatautils.so' || !address.equals(meta.base.add(0xdf30)) || hex(address,16) !== '3f2303d5ff0301d1fd7b01a9f51300f9') throw Error('Metadata entry identity');
  const counts = new Map(); let errors = 0;
  const find = new NativeFunction(address,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
  const keys = Object.fromEntries(['org.quic.camera.GammaData.OfflineGammaOutput','org.quic.camera.gtminfo.OfflineGTMInfo','xiaomi.hdr.previewAeRatio'].map(n=>[n,Memory.allocUtf8String(n)]));
  const hooks=[];
  const helperBases=new Set();
  function addHelper(m) {
    if(m.name!=='libmetadataHelper.so'||helperBases.has(m.base.toString()))return;
    helperBases.add(m.base.toString());
    for (const s of m.enumerateExports().filter(s=>s.type==='function'&&/GetGammaOutput|GetGTMTable|GetPreviewAeRatio/.test(s.name))) {
      hooks.push(Interceptor.attach(s.address,{
        onEnter(args) {
          const key=m.path+':'+s.name,n=(counts.get(key)||0)+1;counts.set(key,n);
          this.row=null;if(n>8)return;
          try {
            const metadata=args[1].readPointer();
            const name=s.name.includes('GetGammaOutput')?'org.quic.camera.GammaData.OfflineGammaOutput':s.name.includes('GetGTMTable')?'org.quic.camera.gtminfo.OfflineGTMInfo':'xiaomi.hdr.previewAeRatio';
            const x=find(metadata,keys[name]),count=Number(x[4].toString()),bytes=entryBytes(x[2],count),data=x[5].and(ptr('0x00ffffffffffffff'));
            this.row={event:'tone-helper-result',path:m.path,symbol:s.name,n,metadata:metadata.toString(),name,tag:x[0],type:x[2],count,bytes,present:bytes>0&&!data.isNull()};
            if(this.row.present){const size=Math.min(bytes,64),range=Process.findRangeByAddress(data);if(!range||!range.protection.includes('r')||data.add(size).compare(range.base.add(range.size))>0)throw Error('Payload range');this.row.head=hex(data,size);}
          }catch(e){errors++;send({event:'gamma-observer-error',error:String(e)});}
        },
        onLeave(result){if(this.row){
          // Other installed listeners may supply the exact-frame tag after
          // this observer enters. Check the consumed metadata on return too.
          try {
            const x=find(ptr(this.row.metadata),keys[this.row.name]);
            this.row.afterBytes=entryBytes(x[2],Number(x[4].toString()));
            this.row.afterPresent=this.row.afterBytes>0&&!x[5].isNull();
          } catch(e){errors++;this.row.afterError=String(e);}
          send({...this.row,status:result.toInt32()});
        }}
      }));
    }
  }
  const observer=Process.attachModuleObserver({onAdded:addHelper});
  send({event:'gamma-observer-ready',readOnly:true,pid:Process.id});
  rpc.exports={stop(){observer.detach();for(const h of hooks)h.detach();Interceptor.flush();return {readOnly:true,errors,counts:Object.fromEntries(counts)};}};
}
