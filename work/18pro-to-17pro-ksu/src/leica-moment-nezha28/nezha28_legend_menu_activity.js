'use strict';
// Resolve the current Activity from framework records; never enumerate the ART heap.
let method=null,globalData=null,previousMode=null,ready=false,selected=false,stopped=false,attempts=0;
let ActivityThread,ActivityClientRecord,Camera,StartControl;
function selectLegendActivity(){
 if(stopped||!ready||selected)return {ready,selected,stopped,attempts,reason:selected?'already-selected':stopped?'stopped':'not-ready'};
 attempts++;
 const records=ActivityThread.currentActivityThread().mActivities.value.values().toArray();
 for(let i=0;i<records.length;i++){
  const record=Java.cast(records[i],ActivityClientRecord),activity=record.activity.value;
  if(activity===null||activity.getClass().getName().toString()!=='com.android.camera.Camera'||activity.isFinishing()||activity.isDestroyed()||!activity.hasWindowFocus())continue;
  Java.cast(activity,Camera).J7(StartControl.create(256));selected=true;
  const result={event:'legend-mode-selected',selection:'activity-record',selected,attempts,recordIndex:i,recordCount:records.length};
  send(result);return result;
 }
 const result={event:'legend-mode-select-pending',selection:'activity-record',selected,attempts,recordCount:records.length,reason:'no-focused-live-camera'};
 send(result);return result;
}
Java.perform(()=>{
 ActivityThread=Java.use('android.app.ActivityThread');
 const app=ActivityThread.currentApplication();
 const version=app.getPackageManager().getPackageInfo('com.android.camera',0).getLongVersionCode().toString();
 if(version!=='660005705')throw new Error('Unexpected Camera version '+version);
 const Entry=Java.use('com.android.camera.features.mode.legendary.LegendaryEnter');
 method=Entry.support.overload();method.implementation=function(){return true;};
 globalData=Java.use('g2.a').g();previousMode=globalData.E(0);globalData.c0(256);
 const registry=Java.use('t3.a').b();
 if(registry.get(256)===null)registry.put(256,Entry.$new(app));
 ActivityClientRecord=Java.use('android.app.ActivityThread$ActivityClientRecord');
 Camera=Java.use('com.android.camera.Camera');
 StartControl=Java.use('com.android.camera.module.loader.base.StartControl');
 ready=true;send({event:'legend-entry-enabled',version,selection:'activity-record',previewTested:false});
 Java.scheduleOnMainThread(()=>{try{selectLegendActivity();}catch(e){send({event:'legend-mode-select-error',error:String(e),attempts});}});
});
rpc.exports={
 retry(){return new Promise((resolve,reject)=>Java.perform(()=>Java.scheduleOnMainThread(()=>{try{resolve(selectLegendActivity());}catch(e){reject(e);}})));},
 stop(){stopped=true;Java.performNow(()=>{if(globalData&&previousMode!==null)globalData.c0(previousMode);if(method)method.implementation=null;});return {restored:true,selected,attempts};}
};
