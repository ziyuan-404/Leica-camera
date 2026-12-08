'use strict';
// Observe original CHI readiness before stopping preview for source installation.
(async()=>{try{
  for(let i=0;i<1200;i++){
    const modules=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/camera/components/com.xiaomi.stats.awb.so');
    const query=modules.length===1?modules[0].base.add(0x18080).readPointer():ptr(0);
    const owner=query.isNull()?null:Process.findModuleByAddress(query);
    if(owner&&owner.path==='/odm/lib64/hw/camera.qcom.core.so'&&Memory.scanSync(owner.base,0x1000,'e3 a2 87 eb 46 e3 0f ff d5 ec 38 7c f6 bb fd 85').length===1){
      send({event:'__leica_ready__',originalChiReady:true,algorithmLoaded:false});return;
    }
    await new Promise(resolve=>setTimeout(resolve,250));
  }
  throw Error('Original CHI interface not ready after 300s; open Camera and complete first-use guide');
}catch(error){send({event:'__leica_failed__',error:String(error)});}})();
