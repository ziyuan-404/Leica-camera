'use strict';
// Trial fallback from each live request's two agreeing original AWB representations.
// New realCCT and old AWB are not proven semantically identical. No metadata writes.
function m9CctCompatibilityCandidate(reading){
  const v=Object.fromEntries(reading.values.map(x=>[x.kind,x])),scalar=v.oldAWBCCT,awb=v.oldAWB;
  if(!v.realCCT||v.realCCT.present||v.realCCT.type!==6||v.realCCT.count!==0)throw new Error('New realCCT not missing');
  if(!scalar||!scalar.present||scalar.type!==1||scalar.count!==1||scalar.typedScalarKind!=='int32'||!Number.isInteger(scalar.typedScalar)||scalar.typedScalar<=0)throw new Error('Old CCT type/count/value');
  if(!awb||!awb.present||awb.type!==0||awb.availableBytes<16||!awb.qcomFirst16||!awb.qcomFirst16.allThreeGainsFinitePositive)throw new Error('Old AWB shape/gains');
  if(awb.qcomFirst16.cctRawU32At0c!==scalar.typedScalar||scalar.rawU32!==scalar.typedScalar)throw new Error('Old CCT/AWB disagree');
  return scalar.typedScalar;
}
if(typeof Process==='undefined')module.exports={candidate:m9CctCompatibilityCandidate};
else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const counts={requests:0,applied:0,originalSuccessPreserved:0,rejected:0,errors:0,traceSuppressed:0},maxLogs=2;
  let stopped=false,logged=0;
  function report(row){if(logged++<maxLogs)send(row);else counts.traceSuppressed++;}
  function outputGuard(p){
    const canonical=p.and(ptr('0x00ffffffffffffff')),range=Process.findRangeByAddress(canonical);
    if(canonical.isNull()||!canonical.and(ptr(3)).isNull()||!range||!range.protection.includes('r')||!range.protection.includes('w')||range.base.add(range.size).sub(canonical).compare(ptr(4))<0)throw new Error('Writable output4B');
    return p; // Preserve its allocation tag for the actual 4B write.
  }
  function afterOriginal(sharedPair,output,retval,context){
    if(stopped)return;
    if(!context||context.kind!=='cct'||context.callerOffset!==0x9810||!Number.isInteger(context.sequence)||context.sequence<1){counts.rejected++;return;}
    counts.requests++;
    const originalStatus=retval.toInt32();
    if(originalStatus>=0){counts.originalSuccessPreserved++;return;}
    let originalOutput,p,written=false;
    try{
      p=outputGuard(output);originalOutput=p.readU32();
      const reader=globalThis.nezha28CCTContractObserver;if(!reader)throw new Error('Live guarded reader absent');
      const reading=reader.readForCompatibility(sharedPair,context),candidate=m9CctCompatibilityCandidate(reading);
      p.writeU32(candidate);written=true;retval.replace(0);counts.applied++;
      report({event:'m9-cct-compatibility-applied',sequence:context.sequence,thread:context.thread,metadata:reading.metadata,owner:reading.owner,values:reading.values,
        originalStatus,originalOutput,candidate,consumerOutput:p.readU32(),consumerReturn:retval.toInt32(),metadataWritten:false,helperOutputBytesWritten:4,
        sourceNewCctEquivalenceProven:false,basis:'same-request original old AWB scalar and AWB+0xc agree',newHooks:false,trialOnly:true});
    }catch(e){
      counts.errors++;
      let restoreError=null;if(written){try{p.writeU32(originalOutput);retval.replace(originalStatus);}catch(r){restoreError=String(r);}}
      report({event:'m9-cct-compatibility-error',sequence:context.sequence,thread:context.thread,error:String(e),restoreError,originalStatus,originalOutput,metadataWritten:false,originalFailurePreserved:!restoreError,trialOnly:true});
    }
  }
  globalThis.nezha28CCTCompatibilityBridge={afterOriginal,stop(){stopped=true;return {counts:{...counts},stopped,processingLimit:null,maxLogs,trialOnly:true,newHooks:false,metadataWritten:false,sourceNewCctEquivalenceProven:false};}};
  rpc.exports={stop(){return globalThis.nezha28CCTCompatibilityBridge.stop();}};
  send({event:'m9-cct-compatibility-ready',newHooks:false,metadataWritten:false,processingLimit:null,maxLogs,sourceNewCctEquivalenceProven:false,requiresExistingExactSourceHelperOnLeave:true,trialOnly:true});
}
