
'use strict';
let method=null;
Java.perform(()=>{
 const app=Java.use('android.app.ActivityThread').currentApplication();
 const version=app.getPackageManager().getPackageInfo('com.android.camera',0).getLongVersionCode().toString();
 if(version!=='670002800')throw new Error('Unexpected Camera version '+version);
 const Entry=Java.use('com.android.camera.features.mode.legendary.LegendaryEnter');
 method=Entry.support.overload();
 method.implementation=function(){return true;};
 const registry=Java.use('u3.a').b();
 if(registry.get(256)===null)registry.put(256,Entry.$new(app));
 send({event:'legend-entry-enabled',version,previewTested:false});
 Java.scheduleOnMainThread(()=>Java.choose('com.android.camera.Camera',{
  onMatch(camera){if(!camera.isFinishing()) {camera.j8(Java.use('com.android.camera.module.loader.base.StartControl').create(256));send({event:'legend-mode-selected'});}},
  onComplete(){}
 }));
});
rpc.exports={stop(){if(method)method.implementation=null;return {restored:true};}};
