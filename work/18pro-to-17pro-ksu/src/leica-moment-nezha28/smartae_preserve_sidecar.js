// Bounded content sidecar: never infer the source-only word on a miss/conflict.
function createSmartaeSidecar(capacity=65536,ttlMs=900000){
 if(!Number.isSafeInteger(capacity)||capacity<1||capacity>65536||!Number.isSafeInteger(ttlMs)||ttlMs<1||ttlMs>900000)throw Error('sidecar bounds');
 const rows=new Map(),counts={published:0,hits:0,misses:0,conflicts:0,capacityRejected:0,expired:0,clockResets:0};let last=0;
 function prune(now){if(!Number.isSafeInteger(now)||now<0)throw Error('clock');if(now<last){rows.clear();counts.clockResets++;}last=now;for(const[key,row]of rows){if(now-row.time<ttlMs)break;rows.delete(key);counts.expired++;}}
 return {
  put(key,word,kind,now){if(typeof key!=='string'||!/^[a-f0-9]{64}$/.test(key)||!Number.isInteger(word)||word<0||word>0xffffffff||!['preview','snapshot'].includes(kind))throw Error('source sidecar input');prune(now);counts.published++;let row=rows.get(key);if(row){if(row.word!==word&&!row.conflict){row.conflict=true;counts.conflicts++;}row.kinds.add(kind);rows.delete(key);}else{if(rows.size>=capacity){counts.capacityRejected++;return false;}row={word,kinds:new Set([kind]),conflict:false};}row.time=now;rows.set(key,row);return true;},
  get(key,now){prune(now);const row=rows.get(key);if(!row){counts.misses++;return {ok:false,reason:'miss-or-expired'};}if(row.conflict){counts.misses++;return {ok:false,reason:'conflicting-source-words'};}counts.hits++;return {ok:true,word:row.word,producerKinds:Array.from(row.kinds).sort(),ageMs:now-row.time};},
  stats(){return {...counts,size:rows.size,capacity,ttlMs};},clear(){rows.clear();}
 };
}
function smartaeSourceWord(bytes){if(bytes.length!==3468)throw Error('source bytes');return(bytes[0x494]|bytes[0x495]<<8|bytes[0x496]<<16|bytes[0x497]<<24)>>>0;}
function smartaeUnpackPreserved(bytes,word){if(!Number.isInteger(word)||word<0||word>0xffffffff)throw Error('source word');const out=smartaeUnpack(bytes);for(let i=0;i<4;i++)out[0x494+i]=(word>>>(i*8))&255;return out;}
