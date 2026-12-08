'use strict';
// Host-only lifecycle/selection check. No Android calls and no phone access.
const assert=require('assert'),fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(__dirname+'/nezha28_legend_menu_activity.js','utf8');
assert(!source.includes('Java.choose')&&!source.includes('setInterval')&&!source.includes('setTimeout'));
function activity(options={}){
 const item={name:'com.android.camera.Camera',finishing:false,destroyed:false,focus:true,calls:0,...options};
 return Object.assign(item,{getClass:()=>({getName:()=>item.name}),isFinishing:()=>item.finishing,isDestroyed:()=>item.destroyed,hasWindowFocus:()=>item.focus,J7(control){assert.strictEqual(control,256);this.calls++;}});
}
function setup(activities){
 const events=[],changes=[],queue=[],method={implementation:null},registry=new Map();
 const types={
  'android.app.ActivityThread':{currentApplication:()=>({getPackageManager:()=>({getPackageInfo:()=>({getLongVersionCode:()=>660005705})})}),currentActivityThread:()=>({mActivities:{value:{values:()=>({toArray:()=>activities.map(a=>({activity:{value:a}}))})}}})},
  'com.android.camera.features.mode.legendary.LegendaryEnter':{support:{overload:()=>method},$new:()=>({entry:true})},
  'g2.a':{g:()=>({E:()=>163,c0:mode=>changes.push(mode)})},
  't3.a':{b:()=>({get:key=>registry.get(key)||null,put:(key,value)=>registry.set(key,value)})},
  'android.app.ActivityThread$ActivityClientRecord':{},'com.android.camera.Camera':{},
  'com.android.camera.module.loader.base.StartControl':{create:mode=>mode}
 };
 const context={Java:{perform:f=>f(),performNow:f=>f(),scheduleOnMainThread:f=>queue.push(f),use:name=>{assert(name in types,name);return types[name];},cast:value=>value},send:event=>events.push(event),rpc:{exports:{}}};
 vm.runInNewContext(source,context);
 return {events,changes,method,registry,rpc:context.rpc.exports,drain(){while(queue.length)queue.shift()();}};
}
(async()=>{
 const activities=[activity({focus:false}),activity({name:'unrelated.Activity'}),activity({finishing:true}),activity({destroyed:true}),activity(),activity()];
 const state=setup(activities);assert.deepStrictEqual(state.changes,[256]);assert.strictEqual(activities[4].calls,0);state.drain();
 assert.deepStrictEqual(activities.map(a=>a.calls),[0,0,0,0,1,0]);assert.strictEqual(state.events.filter(e=>e.event==='legend-mode-selected').length,1);
 const again=state.rpc.retry();state.drain();assert.strictEqual((await again).reason,'already-selected');assert.strictEqual(activities[4].calls,1);
 state.rpc.stop();assert.deepStrictEqual(state.changes,[256,163]);assert.strictEqual(state.method.implementation,null);
 const later=activity({focus:false}),pending=setup([later]);pending.drain();assert.strictEqual(later.calls,0);later.focus=true;
 const retry=pending.rpc.retry();pending.drain();assert.strictEqual((await retry).selected,true);assert.strictEqual(later.calls,1);
 assert.strictEqual(pending.events.filter(e=>e.event==='legend-mode-selected').length,1);
 console.log(JSON.stringify({passed:true,heapScan:false,backgroundPolling:false,lifecycleCases:6,explicitRetry:true,selectsOnce:true,modeRestored:true}));
})().catch(error=>{console.error(error);process.exitCode=1;});
