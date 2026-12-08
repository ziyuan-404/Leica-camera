'use strict';
// Read-only JPEG node instance 1 ownership snapshots at two complete function entries.
// Never calls native code, changes arguments/returns, reads freed descriptors, or hooks free.
const chiJpegSpec={path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'e5af556a7bfd9e1adea21efef7ac64df',sha256:'07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a',
  create:0x395530,destroy:0x39c7f0,
  guards:[
    [0x395530,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
    [0x39c7f0,'5f2403d5611200b43f2303d5fd7bbca9'],
    // Read-only code guards for raw stride 0x80, internal stride 0x58 and property offsets.
    [0x398454,'3c1e198b3913039b800740fd201700fd985340b9381b00b9'],
    [0x39850c,'9f6100711022cc1a0802090a2c6a34b8'],
    [0x398544,'4fab4994261340f9c400148b800400f9'],
    [0x39c890,'006878f8e1031f2ae2031faae3031f2ae49a4994c01240f9']
  ]};
function chiJpegBound(n,max,label){if(!Number.isSafeInteger(n)||n<0||n>max)throw new Error(label+' bound');return n;}
function chiJpegIsNode(id,instance){return id===65537&&instance===1;}
function chiJpegValueBound(id,internal){return internal&&[6,16,21,24].includes(id)?4:128;}
function chiJpegDiff(before,after){
  if(!before)return {creationObserved:false};
  const changes=[];
  for(const key of ['nodeCount','nodesPointer'])if(before[key]!==after[key])changes.push(key);
  const a=before.jpegNodes||[],b=after.jpegNodes||[];
  if(a.length!==b.length)changes.push('jpegNodeCount');
  for(let i=0;i<Math.max(a.length,b.length);i++){
    if(!a[i]||!b[i]){changes.push('node['+i+']');continue;}
    for(const key of ['index','address','propertyCount','propertiesPointer','readError'])if(a[i][key]!==b[i][key])changes.push('node['+i+'].'+key);
    const ap=a[i].properties||[],bp=b[i].properties||[];
    for(let j=0;j<Math.max(ap.length,bp.length);j++){
      if(!ap[j]||!bp[j]){changes.push('node['+i+'].property['+j+']');continue;}
      for(const key of ['id','valuePointer','valueHex','terminated','readError'])if(ap[j][key]!==bp[j][key])changes.push('node['+i+'].property['+j+'].'+key);
    }
  }
  if(before.readError!==after.readError)changes.push('readError');
  return {creationObserved:true,changed:changes.length>0,changes};
}
function chiJpegRules(){
  if(!chiJpegIsNode(65537,1)||chiJpegIsNode(65537,0)||chiJpegIsNode(65536,1))throw new Error('JPEG1 filter');
  if(chiJpegValueBound(6,true)!==4||chiJpegValueBound(24,true)!==4||chiJpegValueBound(6,false)!==128||chiJpegValueBound(25,true)!==128)throw new Error('Value bounds');
  for(const n of [-1,129,NaN,1.5]){let rejected=false;try{chiJpegBound(n,128,'nodes');}catch(_){rejected=true;}if(!rejected)throw new Error('Missing node bound');}
  const before={nodeCount:1,nodesPointer:'a',jpegNodes:[{index:0,address:'b',propertyCount:1,propertiesPointer:'c',properties:[{id:1,valuePointer:'d',valueHex:'313200',terminated:true}]}]};
  const same=JSON.parse(JSON.stringify(before)),changed=JSON.parse(JSON.stringify(before));changed.jpegNodes[0].properties[0].valuePointer='bad';
  if(chiJpegDiff(before,same).changed||!chiJpegDiff(before,changed).changes.includes('node[0].property[0].valuePointer')||chiJpegDiff(null,same).creationObserved)throw new Error('Snapshot comparison');
  return {passed:true,cases:14};
}
if(typeof Process==='undefined')console.log(JSON.stringify(chiJpegRules()));
else{
  chiJpegRules();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const chiJpegHooks=[],chiJpegRecords=new Map(),chiJpegTimers=new Set();
  const chiJpegCounts={creates:0,jpegCreates:0,destroys:0,jpegDestroys:0,destroyReturns:0,errors:0,evictions:0};
  let chiJpegStopped=false,chiJpegBase=null,chiJpegSequence=0;
  function chiJpegHex(bytes){return Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');}
  function chiJpegUntag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function chiJpegKey(p){return chiJpegUntag(p).toString();}
  function chiJpegReadable(p,n,alignment){
    p=chiJpegUntag(p);if(p.isNull()||(alignment>1&&!p.and(ptr(alignment-1)).isNull()))throw new Error('Null or misaligned pointer '+p);
    const r=Process.findRangeByAddress(p);if(!r||!r.protection.includes('r')||r.base.add(r.size).sub(p).compare(ptr(n))<0)throw new Error('Unreadable pointer '+p+' size '+n);
    return p;
  }
  function chiJpegBytes(p,n){return new Uint8Array(chiJpegReadable(p,n,1).readByteArray(n));}
  function chiJpegBuildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return chiJpegHex(new Uint8Array(p.add(16).readByteArray(d)));j+=next;}}
    throw new Error('Build ID absent');
  }
  function chiJpegAddress(p){const out={raw:p.toString()};try{p=p.strip();}catch(_){}out.address=p.toString();const m=Process.findModuleByAddress(p);if(m){out.path=m.path;out.offset=p.sub(m.base).toString();}return out;}
  function chiJpegError(stage,e){chiJpegCounts.errors++;send({event:'chi-jpeg-property-observer-error',stage,error:String(e),readOnly:true});}
  function chiJpegString(p,max,alignment){
    p=chiJpegReadable(p,1,alignment);const r=Process.findRangeByAddress(p),remaining=Number(r.base.add(r.size).sub(p).toString()),n=Math.min(max,remaining),bytes=[];let terminated=false;
    for(let i=0;i<n;i++){const value=p.add(i).readU8();bytes.push(value);if(value===0){terminated=true;break;}}
    const content=terminated?bytes.slice(0,-1):bytes;
    return {valueHex:chiJpegHex(bytes),valueText:content.map(b=>b>=32&&b<127?String.fromCharCode(b):'\\x'+b.toString(16).padStart(2,'0')).join(''),terminated,readBound:max};
  }
  function chiJpegProperties(pointer,count,internal){
    chiJpegBound(count,32,'properties');if(!count)return [];
    const base=chiJpegReadable(pointer,count*16,8),items=[];
    for(let i=0;i<count;i++){
      const p=base.add(i*16),id=p.readU32(),value=p.add(8).readPointer(),item={index:i,address:p.toString(),id,valuePointer:value.toString(),valueAddress:chiJpegKey(value)};
      try{Object.assign(item,chiJpegString(value,chiJpegValueBound(id,internal),internal?8:1));}catch(e){item.readError=String(e);chiJpegCounts.errors++;}
      items.push(item);
    }
    return items;
  }
  function chiJpegSnapshot(pointer,internal){
    const out={descriptor:pointer.toString(),descriptorAddress:chiJpegKey(pointer),layout:internal?'internal-0x58':'raw-0x80',jpegNodes:[]};
    try{
      const p=chiJpegReadable(pointer,16,8),count=chiJpegBound(p.add(internal?0:4).readU32(),128,'nodes'),nodes=p.add(8).readPointer();
      out.nodeCount=count;out.nodesPointer=nodes.toString();if(!count)return out;
      const stride=internal?0x58:0x80,base=chiJpegReadable(nodes,count*stride,8);
      for(let i=0;i<count;i++){
        const node=base.add(i*stride),id=node.add(internal?0x28:8).readU32(),instance=node.add(internal?0x2c:12).readU32();
        if(!chiJpegIsNode(id,instance))continue;
        const item={index:i,address:node.toString(),id,instance};out.jpegNodes.push(item);
        try{item.propertyCount=node.add(internal?0x18:0x50).readU32();const properties=node.add(internal?0x20:0).readPointer();item.propertiesPointer=properties.toString();item.properties=chiJpegProperties(properties,item.propertyCount,internal);}catch(e){item.readError=String(e);chiJpegCounts.errors++;}
      }
    }catch(e){out.readError=String(e);chiJpegCounts.errors++;}
    return out;
  }
  function chiJpegOwnership(raw,internal){
    return internal.jpegNodes.map((node,i)=>({index:node.index,properties:(node.properties||[]).map((property,j)=>{
      const source=raw.jpegNodes[i]&&raw.jpegNodes[i].properties&&raw.jpegNodes[i].properties[j];
      return {index:j,id:property.id,sourceId:source?source.id:null,valuePointerDistinct:source?property.valueAddress!==source.valueAddress:null,valueBytesEqual:source?property.valueHex===source.valueHex:null};
    })}));
  }
  function chiJpegInstall(m){
    if(chiJpegStopped||chiJpegBase!==null||m.path!==chiJpegSpec.path)return;
    try{
      if(chiJpegBuildId(m)!==chiJpegSpec.buildId)throw new Error('Wrong core Build ID');
      for(const [va,expected] of chiJpegSpec.guards)if(chiJpegHex(chiJpegBytes(m.base.add(va),expected.length/2))!==expected)throw new Error('Core code guard '+va.toString(16));
      const createHook=Interceptor.attach(m.base.add(chiJpegSpec.create),{
        onEnter(args){
          chiJpegCounts.creates++;this.chiJpegId=++chiJpegSequence;this.chiJpegInput=chiJpegSnapshot(args[2],false);this.chiJpegCaller=chiJpegAddress(this.returnAddress);
          if(this.chiJpegInput.jpegNodes.length)try{this.chiJpegName=chiJpegString(args[1],192,1);}catch(e){this.chiJpegName={readError:String(e)};chiJpegCounts.errors++;}
        },
        onLeave(ret){
          if(ret.isNull())return;const internal=chiJpegSnapshot(ret,true);if(!internal.jpegNodes.length&&!this.chiJpegInput.jpegNodes.length)return;
          chiJpegCounts.jpegCreates++;const row={id:this.chiJpegId,thread:this.threadId,pipelineName:this.chiJpegName||null,caller:this.chiJpegCaller,input:this.chiJpegInput,created:internal,ownership:chiJpegOwnership(this.chiJpegInput,internal)};
          // Store copied JS values only. No metadata references or native ownership are retained.
          const key=chiJpegKey(ret);chiJpegRecords.set(key,row);if(chiJpegRecords.size>64){chiJpegRecords.delete(chiJpegRecords.keys().next().value);chiJpegCounts.evictions++;}
          send({event:'chi-jpeg-property-created',...row,readOnly:true});
        }
      });
      chiJpegHooks.push(createHook);
      try{chiJpegHooks.push(Interceptor.attach(m.base.add(chiJpegSpec.destroy),{
        onEnter(args){
          chiJpegCounts.destroys++;this.chiJpegKey=chiJpegKey(args[1]);const record=chiJpegRecords.get(this.chiJpegKey),current=chiJpegSnapshot(args[1],true);
          this.chiJpegRelevant=!!record||current.jpegNodes.length>0;if(!this.chiJpegRelevant)return;
          chiJpegCounts.jpegDestroys++;send({event:'chi-jpeg-property-destroy-enter',thread:this.threadId,id:record?record.id:null,pipelineName:record?record.pipelineName:null,caller:chiJpegAddress(this.returnAddress),current,comparison:chiJpegDiff(record?record.created:null,current),readOnly:true});
        },
        onLeave(){
          if(!this.chiJpegRelevant)return;chiJpegCounts.destroyReturns++;
          // The native function has freed the descriptor: do not read it here.
          send({event:'chi-jpeg-property-destroy-return',thread:this.threadId,descriptorAddress:this.chiJpegKey,descriptorReadAfterFree:false,readOnly:true});chiJpegRecords.delete(this.chiJpegKey);
        }
      }));}catch(e){createHook.detach();chiJpegHooks.length=0;throw e;}
      chiJpegBase=m.base.toString();send({event:'chi-jpeg-property-observer-ready',path:m.path,base:chiJpegBase,buildId:chiJpegSpec.buildId,sourceFileSha256:chiJpegSpec.sha256,entries:[chiJpegSpec.create,chiJpegSpec.destroy],midFunctionHooks:false,nativeCalls:false,readOnly:true,ruleCheck:chiJpegRules()});
    }catch(e){chiJpegError('install',e);}
  }
  const chiJpegWatcher=Process.attachModuleObserver({onAdded(m){if(m.path!==chiJpegSpec.path)return;const timer=setTimeout(()=>{chiJpegTimers.delete(timer);if(chiJpegStopped)return;const current=Process.findModuleByAddress(m.base);if(current&&current.base.equals(m.base))chiJpegInstall(current);},100);chiJpegTimers.add(timer);},onRemoved(m){if(m.path!==chiJpegSpec.path||chiJpegBase!==m.base.toString())return;for(const hook of chiJpegHooks)hook.detach();chiJpegHooks.length=0;chiJpegRecords.clear();chiJpegBase=null;send({event:'chi-jpeg-property-observer-module-removed',readOnly:true});}});
  rpc.exports={stop(){chiJpegStopped=true;chiJpegWatcher.detach();for(const timer of chiJpegTimers)clearTimeout(timer);chiJpegTimers.clear();for(const hook of chiJpegHooks)hook.detach();chiJpegHooks.length=0;const result={readOnly:true,counts:chiJpegCounts,unreturnedDescriptors:Array.from(chiJpegRecords.keys()),descriptorReadAfterFree:false};chiJpegRecords.clear();return result;}};
}
