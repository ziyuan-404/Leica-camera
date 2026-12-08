
'use strict';
let method=null, globalData=null, previousMode=null;
Java.perform(()=>{
 const app=Java.use('android.app.ActivityThread').currentApplication();
 const version=app.getPackageManager().getPackageInfo('com.android.camera',0).getLongVersionCode().toString();
 if(version!=='660005705')throw new Error('Unexpected Camera version '+version);
 const Entry=Java.use('com.android.camera.features.mode.legendary.LegendaryEnter');
 method=Entry.support.overload();
 method.implementation=function(){return true;};
 globalData=Java.use('g2.a').g(); previousMode=globalData.E(0);
 globalData.c0(256);
 const registry=Java.use('t3.a').b();
 if(registry.get(256)===null)registry.put(256,Entry.$new(app));
 send({event:'legend-entry-enabled',version,previewTested:false});
 Java.scheduleOnMainThread(()=>Java.choose('com.android.camera.Camera',{
  onMatch(camera){if(!camera.isFinishing()) {camera.J7(Java.use('com.android.camera.module.loader.base.StartControl').create(256));send({event:'legend-mode-selected'});}},
  onComplete(){}
 }));
});
rpc.exports={stop(){Java.performNow(()=>{if(globalData&&previousMode!==null)globalData.c0(previousMode);if(method)method.implementation=null;});return {restored:true};}};
