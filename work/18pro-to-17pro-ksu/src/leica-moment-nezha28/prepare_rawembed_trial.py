#!/usr/bin/env python3
"""Extend existing scoped native trial with original AllinOne and ABI adapters."""
import json
import struct
from pathlib import Path
from prepare_rawembed_probe import ROOT, OUT, PHONE
from prepare_isolated_v84 import identity


def once(text,old,new):
    assert text.count(old)==1,(old[:80],text.count(old))
    return text.replace(old,new)


def main():
    source=ROOT/'src/nezha28-native/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.mialgoallinone.so'
    data,row,syms,rels,read=identity(source)
    assert row['sha256']=='0ccb5e69345ff4428f99212ee366d27cf95c297696da8b069363888539d5939e'
    vptr=syms['_ZTV28MiAlgoAllinOnePluginProvider']+16
    def value(at):
        r=rels.get(at)
        return r['value']+r['addend'] if r else struct.unpack('<Q',read(at,8))[0]
    creator=value(vptr+0x20);connect=syms['miviconnect']
    rows=json.loads((OUT/'manifest.json').read_text())
    rows[-1].update(connect=connect,connectHead=read(connect,16).hex(),vptr=vptr,
        canonical='com.xiaomi.plugin.mialgoallinone',alias='com.xiaomi.plugin.mialgoallinone.nezha28',
        creator=dict(va=creator,head=read(creator,16).hex()),filterImports=[])
    _,jpegid,jsyms,jrels,jread=identity(ROOT/'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.jpegrAggr.so')
    assert jpegid['sha256']=='fa63e66846bafbb32b756a71b3e6cc87cabf1fdfba9859f3c81345d41575ddc8'
    def jvalue(at):
        r=jrels.get(at)
        return r['value']+r['addend'] if r else struct.unpack('<Q',jread(at,8))[0]
    jvptr=jsyms['_ZTV23jpegrAggrPluginProvider']+16;jcreator=jvalue(jvptr+0x20);jconnect=jsyms['miviconnect']
    jrow=next(r for r in rows if r['file']=='com.xiaomi.plugin.jpegrAggr.so')
    jrow.update(connect=jconnect,connectHead=jread(jconnect,16).hex(),vptr=jvptr,
        canonical='com.xiaomi.plugin.jpegrAggr',alias='com.xiaomi.plugin.jpegrAggr.nezha28',
        creator=dict(va=jcreator,head=jread(jcreator,16).hex()),filterImports=[])
    script=(OUT.parent/'nezha-algoup-trial.js').read_text()
    first=script.splitlines()[1];spec=json.loads(first.removeprefix('const isolatedFactorySpec=').removesuffix(';'))
    spec['groups'].append(dict(name='raw_original_100',directory=PHONE,files=rows))
    script=once(script,first,'const isolatedFactorySpec='+json.dumps(spec)+';')
    script=once(script,"'libSNPE.so'];","'libSNPE.so','libion.so','libdmabufheap.so','libprotobuf-cpp-lite-21.12.so','libprotobuf-cpp-full-21.12.so','libmetatagwrapper.so','libjpeg.so','libexif.so','libimage_io.so','libultrahdr.so','libcrypto.so','libssl.so','libcom.xiaomi.threadpool.so','libabnormal_img_dectect.so','libcamera.xiaomi.catchlog.so'];")
    script=once(script,"'com.xiaomi.plugin.mileicafilter','com.xiaomi.plugin.filmnoise','com.xiaomi.plugin.legendST',","'com.xiaomi.plugin.jpegrAggr','com.xiaomi.plugin.mialgoallinone','com.xiaomi.plugin.mileicafilter','com.xiaomi.plugin.filmnoise','com.xiaomi.plugin.legendST',")
    wrapper=value(syms['_ZTV20MiAlgoAllinOnePlugin']+16+0x10)
    assert wrapper==0x46c98 and read(wrapper,16).hex()=='3f2303d5ff4303d1fd7b0aa9f55b00f9'
    h=0x811c9dc5
    for b in read(wrapper,0x1d0):h=((h^b)*0x1000193)&0xffffffff
    marker="const pluginSpecs={\n  'com.xiaomi.plugin.asd.so'"
    entry=dict(id=row['buildId'],sha256=row['sha256'],wrapper=wrapper,hash=h,path=rows[-1]['path'])
    script=once(script,marker,"const pluginSpecs={\n  'com.xiaomi.plugin.mialgoallinone.so':"+json.dumps(entry)+",\n  'com.xiaomi.plugin.asd.so'")
    jwrapper=jvalue(jsyms['_ZTV15jpegrAggrPlugin']+16+0x10);jh=0x811c9dc5
    assert jwrapper==0x28ea8 and jread(jwrapper,16).hex()=='3f2303d5ff4303d1fd7b0aa9f55b00f9'
    for b in jread(jwrapper,0x1d0):jh=((jh^b)*0x1000193)&0xffffffff
    jentry=dict(id=jpegid['buildId'],sha256=jpegid['sha256'],wrapper=jwrapper,hash=jh,path=jrow['path'])
    marker="const pluginSpecs={\n  'com.xiaomi.plugin.mialgoallinone.so':"
    script=once(script,marker,"const pluginSpecs={\n  'com.xiaomi.plugin.jpegrAggr.so':"+json.dumps(jentry)+",\n  'com.xiaomi.plugin.mialgoallinone.so':")
    # Existing request adapter already clones maps and string vectors with native C++ helpers.
    start=script.index("const pluginSpecs={\n  'com.xiaomi.plugin.offcamformatconvertor.so'")
    end=script.index('trialStops.push(["legend_offcam_preprocess_abi_jpeg_trial.js"',start)
    part=script[start:end]
    request=syms['_ZN20MiAlgoAllinOnePlugin14processRequestEP18ProcessRequestInfo']
    entry=dict(id=row['buildId'],preProcess=0,request=request,requestHead=read(request,16).hex(),path=rows[-1]['path'])
    part=once(part,'const pluginSpecs={','const pluginSpecs={\n  "com.xiaomi.plugin.mialgoallinone.so":'+json.dumps(entry)+',')
    jentry=dict(id=jpegid['buildId'],preProcess=0,request=0x1bcd8,requestHead=jread(0x1bcd8,16).hex(),path=jrow['path'])
    part=once(part,'const pluginSpecs={','const pluginSpecs={\n  "com.xiaomi.plugin.jpegrAggr.so":'+json.dumps(jentry)+',')
    part=once(part,'Object.keys(pluginSpecs).length===3','Object.keys(pluginSpecs).length===5')
    part=once(part,'if(stopRequested||requestInstalled.has(m.name)||!pluginSpecs[m.name]||!vectorCopy)return;',
        'if(stopRequested||requestInstalled.has(m.name)||!pluginSpecs[m.name]||!vectorCopy)return;\n    if(pluginSpecs[m.name].path&&m.path!==pluginSpecs[m.name].path)return;')
    part=once(part,'if(stopRequested||installed.has(m.name)||!pluginSpecs[m.name])return;',
        'if(stopRequested||installed.has(m.name)||!pluginSpecs[m.name]||pluginSpecs[m.name].preProcess===0)return;')
    old='if(m.path!=="/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name)return;'
    assert part.count(old)==2
    part=part.replace(old,'if(!pluginSpecs[m.name]||m.path!==(pluginSpecs[m.name].path||"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name))return;')
    old='for(const name of Object.keys(pluginSpecs)){const m=Process.enumerateModules().find(m=>m.path==="/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+name);if(m)addRequestPlugin(m);}'
    part=once(part,old,'for(const m of Process.enumerateModules())if(pluginSpecs[m.name])addRequestPlugin(m);')
    script=script[:start]+part+script[end:]
    marker='loaderState={engine,plugin,pluginId,helper,metatag,connect,ext,load,dlopenAddress,directory,mode};'
    script=once(script,marker,marker+'globalThis.armRawMetadataHelper(ext,directory,dlopenAddress);')
    lifecycle=(ROOT/'src/leica-moment-nezha28/legend_raw_lifetime_trial.js').read_text()
    for va in [0x45044,0x452ec,0x259a4,0x43ae8]:assert read(va,16).hex() in lifecycle
    script=once(script,'rpc.exports={load(){const values=trialLoads.map(load=>load());',lifecycle+'\nrpc.exports={load(){const values=trialLoads.map(load=>load());')
    (OUT/'native-raw-trial.js').write_text(script)
    # Verify selection including negative cases against the exact generated function.
    selector=script.split('function privateFactoryChoice(scope,name){',1)[1].split('\nfunction privateFactoryHex',1)[0]
    check='function privateFactoryChoice(scope,name){'+selector+'\n'
    check+='const assert=require("node:assert/strict"); const name="com.xiaomi.plugin.mialgoallinone";\n'
    check+='for(const legend of [1,2])assert.equal(privateFactoryChoice({type:0,module:256,operation:0x9002,legend},name),name+".nezha28");\n'
    check+='for(const patch of [{module:163},{legend:0},{operation:0x9008},{type:9}])assert.equal(privateFactoryChoice({type:0,module:256,operation:0x9002,legend:1,...patch},name),null);\n'
    check+=next(line.strip() for line in lifecycle.splitlines() if line.strip().startswith('const tofGridFits='))+'\n'
    check+='for(const [w,h,expected] of [[0,0,true],[8,8,true],[8,16,true],[1,128,true],[1,129,false],[16,16,false],[0x8000,0x4381,false],[65535,65535,false]])assert.equal(tofGridFits(w,h),expected);\n'
    (OUT/'check-scope.js').write_text(check)
    print(json.dumps(dict(output=str(OUT/'native-raw-trial.js'),wrapper=wrapper,wrapperHash=h,source=row)))

if __name__=='__main__':main()
