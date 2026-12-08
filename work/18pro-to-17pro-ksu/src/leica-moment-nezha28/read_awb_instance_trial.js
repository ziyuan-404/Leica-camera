'use strict';
// One synchronous snapshot, no hooks/native calls/metadata writes or per-frame work.
function span(p,n){
  const a=p.and(ptr('0x00ffffffffffffff')),r=Process.findRangeByAddress(a);
  if(a.isNull()||!r||!r.protection.includes('r')||n<0||n>4096||a.add(n).compare(r.base.add(r.size))>0)throw new Error('Unreadable span');
  return p;
}
function bytes(p,n){return Array.from(new Uint8Array(span(p,n).readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
function text(p){
  span(p,24);const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;
  if(!Number.isInteger(n)||n<0||n>256)throw new Error('Sensor name bound');
  return n?span(long?p.add(16).readPointer():p.add(1),n).readUtf8String(n):'';
}
const m=Process.getModuleByName('libawbcore.so');
if(m.path!=='/odm/lib64/camera/components/libawbcore.so'||Process.arch!=='arm64')throw new Error('Exact target required');
for(const [name,va,head] of [
  ['_Z9AWBCreateP16MiAWBCreateParam',0x1c4070,'f70f1cf8f65701a9f44f02a9fd7b03a9'],
  ['_ZN10TuningData19GetSensorModuleNameEv',0x1e1598,'01200091e00308aa5c88fc17'],
])if(!m.getExportByName(name).equals(m.base.add(va))||bytes(m.base.add(va),head.length/2)!==head)throw new Error('Exact target entry '+name);
const table=m.getExportByName('awbcore');if(!table.equals(m.base.add(0x441d18)))throw new Error('Exact instance table');
const rows=[];
for(let i=0;i<16;i++){
  const core=span(table.add(8*i),8).readPointer();if(core.isNull())continue;
  const manager=span(core,0x18).add(0x10).readPointer();
  rows.push({slot:i,core:core.toString(),manager:manager.toString(),sensorModuleName:text(span(manager,40).add(16)),
    cameraIdRaw:span(manager.add(0x3a8),4).readU32()});
}
const result={event:'awb-instance-snapshot',provider:Process.id,rows,readOnly:true,nativeCalls:false,hooks:0,metadataWritten:false,
  lifetimeCaveat:'Snapshot only; concurrent object destruction is not locked, no pointer is reused.'};
send(result);rpc.exports={stop(){return result;}};
