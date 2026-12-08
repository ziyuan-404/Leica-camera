'use strict';
const methods=[];let writes=0;
Java.perform(()=>{
 const name='com.xiaomi.sessionparams.legendMode';
 const write=Java.use('j9.C1').a.overload('ga.C0','java.lang.Object');methods.push(write);
 write.implementation=function(key,value){const result=write.call(this,key,value);if(String(key.b())===name)send({event:'legend-app-stored',value:String(value),present:this.b.value.containsKey(key)});return result;};
 const builder=Java.use('android.hardware.camera2.CaptureRequest$Builder');
 const set=builder.set.overload('android.hardware.camera2.CaptureRequest$Key','java.lang.Object');methods.push(set);
 set.implementation=function(key,value){const result=set.call(this,key,value);if(String(key.getName())===name){writes++;send({event:'legend-builder-write',value:String(value),readback:String(this.get(key))});}return result;};
 const configure=Java.use('android.hardware.camera2.params.SessionConfiguration').setSessionParameters.overload('android.hardware.camera2.CaptureRequest');methods.push(configure);
 configure.implementation=function(request){const key=Java.cast(Java.use('ga.x0').f0.value.a(),Java.use('android.hardware.camera2.CaptureRequest$Key'));send({event:'legend-app-session',value:String(request.get(key))});return configure.call(this,request);};
 send({event:'ready'});
 Java.scheduleOnMainThread(()=>Java.choose('com.android.camera.Camera',{onMatch(camera){if(!camera.isFinishing())camera.J7(Java.use('com.android.camera.module.loader.base.StartControl').create(256));},onComplete(){}}));
});
rpc.exports={stop(){Java.performNow(()=>{for(const m of methods)m.implementation=null;});return {writes};}};
