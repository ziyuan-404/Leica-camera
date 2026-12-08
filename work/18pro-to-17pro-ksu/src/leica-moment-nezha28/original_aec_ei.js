'use strict';
function aecEiImports(){
 const core=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so','e5af556a7bfd9e1adea21efef7ac64df');
 const query=new NativeFunction(privateFactoryGuard(core,{va:0x351870,head:'5f2403d52300805266c44a1400000000'}),'int',['pointer','pointer','pointer']);
 const tag=Memory.alloc(4);
 if(query(Memory.allocUtf8String('com.xiaomi.camera.eiParams'),Memory.allocUtf8String('loficEnable'),tag)||tag.readU32()===0xffffffff){tag.writeU32(0xffffffff);send({event:'aec-ei-unregistered',semantics:'original calloc-zero; no request read'});}
 const moduleTag=Memory.alloc(4);
 if(query(Memory.allocUtf8String('xiaomi.app'),Memory.allocUtf8String('module'),moduleTag)||moduleTag.readU32()===0xffffffff)throw Error('Actual camera module tag absent');
 return {module_tag:moduleTag,lofic_tag:tag,request_data:privateFactoryGuard(core,{va:0x1597900,head:'3f2303d5ff4301d1fd7b01a9f85f02a9'})};
}
