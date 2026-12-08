'use strict';
// Offline shape/inverse checks only; no Android/native registry execution.
const fs=require('fs'),path=require('path'),assert=require('assert'),crypto=require('crypto');
const read=n=>fs.readFileSync(path.join(__dirname,n),'utf8');
const before=read('observe_m9_metadata_videoexif_trial.js'),after=read('observe_m9_metadata_videoexif_registry_trial.js');
const original='const rows=m9MetaNames.map(row=>';
const expanded="const rows=m9MetaNames.concat([[null,null,'com.xiaomi.camera.videoDebugInfo.awbCCT']]).map(row=>";
const scope="queryScope:'global-vendor-ID-registry; request-item-presence-is-separate',";
assert.equal(after.split(expanded).length,2);assert.equal(after.split(scope).length,2);
assert.equal(after.replace(expanded,original).replace(scope,''),before);
assert.equal((after.match(/new NativeFunction\(/g)||[]).length,(before.match(/new NativeFunction\(/g)||[]).length);
assert.equal(after.slice(after.indexOf('stop(){')),before.slice(before.indexOf('stop(){')));
assert(after.includes("query(name,out);return {name:row[2],status,id:out.readU32()};"));
assert(after.includes("m9MetaGuard(m,0xdfd0,'3f2303d5fd7bbca9f70b00f9f65702a9')"));
const result={passed:true,hostOnly:true,nativeRegistryExecuted:false,wholeFileInverse:true,extraNames:1,newHooks:false,stopChanged:false,metadataWritten:false,sha256:crypto.createHash('sha256').update(after).digest('hex')};
fs.writeFileSync(path.resolve(__dirname,'../../evidence/leica-moment-nezha28/phone-integration/m9-cct-registry-host-check.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
