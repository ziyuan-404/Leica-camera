#!/usr/bin/env python3
"""Compose one cold App agent from existing guarded source18 probes."""
from pathlib import Path
import hashlib
import json
import subprocess

SRC = Path(__file__).resolve().parent
OUT = SRC.parents[1] / 'evidence/leica-moment-nezha28/resume-20261008'

def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new, 1)

def main():
    marker = "if (typeof Java === 'undefined' || !Java.available) {"
    gate = (SRC / 'camera_gate_probe.js').read_text().split(marker)[0]
    feature = (SRC / 'camera_feature_probe.js').read_text()
    feature = once(feature, "[Common, 't1', 'boolean', true]", "[Common, 't1', 'boolean', true],\n      [Common, 'b3', 'boolean', false]")
    feature = once(feature, '      featureFactoryCalls++;', '''      featureFactoryCalls++;
      // Queue after the first factory returns; do not re-enter Pe.b initialization.
      if (featureFactoryCalls === 1) Java.scheduleOnMainThread(() => {
        try { styleTrial.install(); legendTrial.install(); }
        catch (error) { send({event:'original-trial', rejected:String(error)}); }
      });''')
    assert feature.count(marker) == 1
    feature = feature.split(marker)[0]
    style = (SRC / 'original_style_trial.js').read_text().split('rpc.exports = {')[0]
    style = once(style, '[163, 167].includes(mode)', 'mode === 167')
    style = once(style, 'Only rear photo/pro list eligibility', 'Only rear pro list eligibility')
    keys = (SRC.parent / 'leica-moment-nezha28/legend_app_keys_trial.js').read_text()
    keys = once(keys, "version !== '660005705'", "version !== '680019600'")
    keys = keys.replace("'j9.e'", "'l9.h'")
    keys = once(keys, 'Java.perform(() => {', 'function installKeys() {')
    keys = once(keys, "});\nrpc.exports = {stop()", "}\nrpc.exports = {stop()")
    keys = keys.split('rpc.exports = {')[0]
    code = gate + '\nconst styleTrial=(()=>{let installed=false;\n' + style + '''
return {install:installOriginalTrial, status:()=>({installed,hooks:originalHooks.length}),restore:originalRestore};})();
// The source component reuses its mutable list; every adapter must own a snapshot.
function legendAdapterSnapshot(items, selected, ArrayList, Item) {
 const snapshot=ArrayList.$new(),values=[];
 for(let i=0;i<items.size();i++)values.push(String(Java.cast(items.get(i),Item).r.value));
 if(values.join(',')!=='M3,M10R,M9'&&values.join(',')!=='M3,M9')
  throw Error('Unexpected Legend adapter values: '+values.join(','));
 if(!Number.isInteger(selected)||selected<0||selected>=values.length)
  throw Error('Invalid Legend selected index: '+selected);
 const wanted=values[selected]==='M10R'?'M9':values[selected];
 let index=-1;
 for(let i=0;i<items.size();i++)if(values[i]!=='M10R') {
  if(values[i]===wanted)index=snapshot.size();
  snapshot.add(items.get(i));
 }
 return {items:snapshot,selected:index,values};
}
function installLegendLabels() {
 const names=new Map([
  [0x7f140b85,'徕卡一瞬'],[0x7f140ba1,'徕卡一瞬'],[0x7f140ba2,'徕卡一瞬'],
  [0x7f140c4c,'徕卡一瞬'],[0x7f14034f,'徕卡一瞬'],
  [0x7f14091a,'M3'],[0x7f14091b,'M3'],[0x7f140924,'M3'],
  [0x7f14091d,'M9'],[0x7f14091e,'M9'],[0x7f140925,'M9']
 ]);
 const text=Java.use('android.content.res.Resources').getText.overload('int');
 const StringClass=Java.use('java.lang.String');
 if(text.implementation!==null)throw Error('Resource hook already owned');
 text.implementation=function(id) {
  const value=names.get(id);
  if(value!==undefined&&String(this.getResourcePackageName(id))==='com.android.camera')
   return StringClass.$new(value);
  return text.call(this,id);
 };
}
const legendTrial=(()=>{
''' + keys + '''
let installed=false,constructor=null;
return {install(){
 if(installed)return;
 installKeys();
 constructor=Java.use('c6.g').$init.overload('int','android.content.Context','java.util.List','boolean');
 const ArrayList=Java.use('java.util.ArrayList');
 const Item=Java.use('com.android.camera.data.data.d');
 if(constructor.implementation!==null)throw Error('Legend adapter hook already owned');
 constructor.implementation=function(selected,context,items,flag){
  const snapshot=legendAdapterSnapshot(items,selected,ArrayList,Item);
  const result=constructor.call(this,snapshot.selected,context,snapshot.items,flag);
  send({event:'source18-legend-adapter',values:snapshot.values,selected,snapshotSelected:snapshot.selected,
        sourceValuesUnchanged:true,privateSnapshot:true});
  return result;
 };
 installed=true;
 send({event:'source18-legend-compat-ready',caps:'l9.h',freshAdapterLists:true,sourceValuesUnchanged:true});
},status:()=>({installed,calls,changed,sessionCalls,sessionChanged,cacheSeen,cachePatched,cacheErrors})};})();
''' + feature + '''
const featureRpc=rpc.exports;
rpc.exports={
 status:()=>({feature:featureRpc.status(),style:styleTrial.status(),legend:legendTrial.status()}),
 selectmode(mode){
  if(![163,167,256,162,171,175].includes(mode))throw Error('Unsupported test mode');
  return new Promise((resolve,reject)=>Java.perform(()=>Java.scheduleOnMainThread(()=>{
   try{
    const Thread=Java.use('android.app.ActivityThread');
    const Record=Java.use('android.app.ActivityThread$ActivityClientRecord');
    const Camera=Java.use('com.android.camera.Camera');
    const Start=Java.use('com.android.camera.module.loader.base.StartControl');
    for(const item of Thread.currentActivityThread().mActivities.value.values().toArray()){
     const activity=Java.cast(item,Record).activity.value;
     if(activity===null||String(activity.getClass().getName())!=='com.android.camera.Camera'||
        activity.isFinishing()||activity.isDestroyed()||!activity.hasWindowFocus())continue;
     // Match source18 FragmentModeSelector: publish DataItemGlobal before reset8.
     Java.use('g2.a').g().b0(mode);
     Java.cast(activity,Camera).i8(Start.create(mode).setResetType(8));
     const result={event:'source18-original-mode-selected',mode,pid:Process.id};send(result);resolve(result);return;
    }
    throw Error('No focused Camera');
   }catch(error){reject(error);}
  })));
 },
 stop(){throw Error('Cold feature published; force-stop App to restore');}
};
if(typeof Java==='undefined'||!Java.available)send({event:'feature-rejected',reason:'ART unavailable'});
else Java.perform(()=>{
 try{installLegendLabels();install();}
 catch(error){send({event:'feature-rejected',reason:String(error)});}
});
'''
    target = OUT / 'app-single-v83.js'
    target.write_text(code)
    subprocess.run(['node','--check',str(target)],check=True)
    report={'output':str(target),'sha256':hashlib.sha256(code.encode()).hexdigest(),
            'singleAgent':True,'sourceApkVersion':680019600,'nativeUnchanged':'v77 21-component frozen script; provider PID must be read live',
            'limits':'Process lifetime trial; full observer not installed after task-boundary SIGSEGV; original App logs used; no boot persistence'}
    (OUT/'app-single-v83.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
