#!/usr/bin/env python3
"""Check original helper entries/callers and true tag names, without executing ELF."""
import hashlib
import json
from pathlib import Path
import re
import struct
from check_m9_helper_loader_abi import readva, ROOT

def main():
    script=Path(__file__).with_name('observe_m9_metadata_trial.js')
    text=script.read_text()
    helper=ROOT/'src/nezha28-native/odm/lib64/libmetadataHelper.so'
    plugin=ROOT/'src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so'
    phone=ROOT/'evidence/leica-moment-nezha28/phone-integration'
    for entry in (0x277dc,0x3be10):
        assert readva(helper,entry,16).hex()=='3f2303d5ff4301d1fd7b02a9f65703a9'
    assert readva(phone/'target-metadatautils.so',0xdfd0,16).hex()=='3f2303d5fd7bbca9f70b00f9f65702a9'
    for caller,slot in ((0x9810,0x2c0),(0x9ae4,0x378)):
        assert int.from_bytes(readva(plugin,caller-4,4),'little')==0xd63f0100
        expected=0xf9400000|((slot//8)<<10)|(8<<5)|8
        assert int.from_bytes(readva(plugin,caller-20,4),'little')==expected
    for source,target,name in re.findall(r"\[(\d+),(null|\d+),'([^']+)'\]",text):
        for path,index in ((ROOT/'src/nezha28-native/odm/lib64/libmetatagwrapper.so',source),(phone/'target-libmetatagwrapper.so',target)):
            if index=='null':continue
            va=struct.unpack('<Q',readva(path,0xc008+int(index)*8,8))[0]
            assert readva(path,va,len(name)+1)==name.encode()+b'\0'
    for forbidden in ('Interceptor.replace','Memory.protect','writePointer','writeFloat','retval.replace','setInterval'):
        assert forbidden not in text
    assert 'sourceWrapperInitializedByProbe:false' in text and 'metadataWritten:false' in text
    assert 'helper.base.add(0x49078).readPointer()' in text and 'finalQuery:m9MetaLastQuery' in text
    stop=text.split('    stop(){',1)[1].split('\n  };',1)[0]
    assert all(call not in stop for call in ('m9MetaQuery(', 'NativeFunction(', 'm9MetaSourceWrapper(', '.readPointer(', '.readU32('))
    assert 'stopNativeQueryPerformed:false' in stop and 'lastEntrySourceWrapper:m9MetaLastEntrySourceWrapper' in stop
    assert "if(kind==='cct'&&cctContract&&!globalThis.nezha28CCTCompatibilityBridge)cctContract.sample(args[1],{kind,callerOffset:caller,sequence,thread:this.threadId})" in text
    assert text.index('if(this.m9MetaReport)send(row);')<text.index('bridge.afterOriginal(')
    assert "if(sequence>16&&!(kind==='cct'&&globalThis.nezha28CCTCompatibilityBridge))return" in text
    result={'passed':True,'checks':13,'sourceELFExecuted':False,'phoneUsed':False,'sha256':hashlib.sha256(script.read_bytes()).hexdigest()}
    (phone/'m9-metadata-observer-check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__':main()
