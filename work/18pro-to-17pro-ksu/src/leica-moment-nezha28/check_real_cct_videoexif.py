#!/usr/bin/env python3
"""Offline exact-ELF producer guard; no Android/native execution or metadata writes."""
import hashlib,json,struct
from pathlib import Path
from check_snapshot_request_abi import ROOT,elf_loads_and_id
SPECS=json.loads(r'''{
  "source_core": {
    "path": "src/nezha28-native/odm/lib64/hw/camera.qcom.core.so",
    "sha256": "0dc6828a8746e93b5127a0b21db0346a89fe342d6e0cd16f14955966459ccef1",
    "buildId": "2fa22ff8bd4beec8d2367abb5f3070aa",
    "sites": [
      {
        "va": 22622488,
        "bytes": "0c5898528002178b2c00a0726100805282020c8b83248052f8190094",
        "meaning": "type3 VideoExif this+1c2c0 size124"
      },
      {
        "va": 22642892,
        "bytes": "8a734091a08301d15b610a91",
        "meaning": "publish x27=this+1c298"
      },
      {
        "va": 22643176,
        "bytes": "6fb340b96f4f01b9",
        "meaning": "VideoExif88 to new realCCT"
      },
      {
        "va": 22643580,
        "bytes": "0b868052",
        "meaning": "header0430"
      },
      {
        "va": 22643700,
        "bytes": "ebeb0179",
        "meaning": "header atspf4"
      },
      {
        "va": 22644828,
        "bytes": "7043ca3ce81f00916743c93ce3d3039166434bfc10f18f3ce85f0091e7638f3c63821ff806f10ffc",
        "meaning": "VideoExif6c 40B to blob after2B header"
      },
      {
        "va": 23978232,
        "bytes": "4b7c21000000000000000000000000002a00000000000000",
        "meaning": "awbCCT name/count42"
      },
      {
        "va": 22618192,
        "bytes": "83b489522300a0722368633843230034",
        "meaning": "optional VideoExif publishing gate"
      }
    ]
  },
  "target_core": {
    "path": "evidence/leica-moment-nezha28/phone-integration/target-camera.qcom.core.so",
    "sha256": "07578081d35ae6e038e2accf85f52cb6eac788a2c1b188791db28b64a9f64f0a",
    "buildId": "e5af556a7bfd9e1adea21efef7ac64df",
    "sites": [
      {
        "va": 22398540,
        "bytes": "0b58985280021b8b2b00a0726100805282020b8b832480528f170094",
        "meaning": "type3 VideoExif this+1c2c0 size124"
      },
      {
        "va": 22416584,
        "bytes": "4a73409149cf41915b610a91",
        "meaning": "publish x27=this+1c298"
      },
      {
        "va": 22417272,
        "bytes": "03868052",
        "meaning": "header0430"
      },
      {
        "va": 22417376,
        "bytes": "e3eb0179",
        "meaning": "header atspf4"
      },
      {
        "va": 22418520,
        "bytes": "7043ca3ce81f00916743c93ce3d3039166434bfc10f18f3ce85f0091e7638f3c63821ff806f10ffc",
        "meaning": "VideoExif6c 40B to blob after2B header"
      },
      {
        "va": 23732360,
        "bytes": "6dc920000000000000000000000000002a00000000000000",
        "meaning": "awbCCT name/count42"
      }
    ]
  },
  "source_awb_wrapper": {
    "path": "evidence/leica-moment-nezha28/phone-integration/cct-semantic-source/odm/lib64/camera/components/com.xiaomi.stats.awb.so",
    "sha256": "b929d774e4ed8733bed615a662b03b45dc40e7e6fad2585ef54f4906324b59ed",
    "buildId": "2430677333d35c71da550ba4210e9708",
    "sites": [
      {
        "va": 54552,
        "bytes": "e4008052eac30591",
        "meaning": "OEM type3 asks AWBGetParam7"
      },
      {
        "va": 54616,
        "bytes": "60013fd6",
        "meaning": "calls AWBGetParam"
      },
      {
        "va": 54844,
        "bytes": "12c3c63c52c3863c13c3c73c53c3873c19c348fc59c308fc",
        "meaning": "copies VideoExif6c to93 incl88"
      }
    ]
  },
  "target_awb_wrapper": {
    "path": "evidence/leica-moment-nezha28/phone-integration/target-awb-20261008/com.xiaomi.stats.awb.so",
    "sha256": "f2e5ccab06c15e9a9777ce7b8e556aab329ea27e90971898be68fc0a9e492f1e",
    "buildId": "8ebf7bc745687a3b527d076cc3a546c1",
    "sites": [
      {
        "va": 48152,
        "bytes": "e4008052eac30591",
        "meaning": "OEM type3 asks AWBGetParam7"
      },
      {
        "va": 48216,
        "bytes": "60013fd6",
        "meaning": "calls AWBGetParam"
      },
      {
        "va": 48444,
        "bytes": "12c3c63c52c3863c13c3c73c53c3873c19c348fc59c308fc",
        "meaning": "copies VideoExif6c to93 incl88"
      }
    ]
  },
  "source_awb_core": {
    "path": "evidence/leica-moment-nezha28/phone-integration/cct-semantic-source/odm/lib64/camera/components/libawbcore.so",
    "sha256": "a7a693e2f42b6c010bffd3fec37b71716d29c059cfe6e96ef35e02bed85c1749",
    "buildId": "fcb3c5d9b18652086052dd375b6a711dacfde8b5",
    "sites": [
      {
        "va": 1260368,
        "bytes": "8c925df98d0140b90d5400b98d0540b90d5800b9",
        "meaning": "AlgoWrite gets stored SAT result3b20"
      },
      {
        "va": 1260480,
        "bytes": "880940b94a4145f9088800b9",
        "meaning": "SAT+8 to VideoExif88"
      },
      {
        "va": 1263104,
        "bytes": "d0cbff97601a5df9ded1ff9768165df962825df9638a5df9e40300aa60921df9e00308aae10314aaeaccff9760165df9b0b1ff97",
        "meaning": "ColorSync/GetSAT stored3b20 before ColorPreference"
      },
      {
        "va": 1735852,
        "bytes": "08379a524800a0720000088bc0035fd6",
        "meaning": "GetSAT returns ColorSync2d1b8"
      },
      {
        "va": 1736644,
        "bytes": "08379a524800a0721600088b",
        "meaning": "MainProcess SAT base2d1b8"
      },
      {
        "va": 1736692,
        "bytes": "481840b9c80a00b9",
        "meaning": "SAT CCT from SkinGrayCombRes18"
      },
      {
        "va": 2147772,
        "bytes": "00802791c0035fd6",
        "meaning": "GetVideoExif manager9e0"
      },
      {
        "va": 2147524,
        "bytes": "00104bb9c0035fd6",
        "meaning": "GetCCT managerb10 distinct"
      },
      {
        "va": 2042024,
        "bytes": "681240f9280800b4800a40f9ebcffc97681240f9e10300aa8224805294248052e00308aad5b5fc97742a00b941000014",
        "meaning": "GetParam7 copies VideoExif124"
      },
      {
        "va": 1215872,
        "bytes": "d01600d0112241f91002099120021fd6",
        "meaning": "GetSAT PLT"
      },
      {
        "va": 1206368,
        "bytes": "d01600d011da47f910c23e9120021fd6",
        "meaning": "GetVideoExif PLT"
      },
      {
        "va": 1210832,
        "bytes": "d01600d0113644f910a2219120021fd6",
        "meaning": "ColorPreference PLT"
      }
    ]
  },
  "target_awb_core": {
    "path": "evidence/leica-moment-nezha28/phone-integration/target-awb-20261008/libawbcore.so",
    "sha256": "fc8a0ff6b8e626deee23a33c7d9313578882054e852e905be09a68b1bc740775",
    "buildId": "df2a18bce837918fce159d0992dfe3ce85874ebe",
    "sites": [
      {
        "va": 1138400,
        "bytes": "8c865ef98d0140b90d5400b98d0540b90d5800b9",
        "meaning": "AlgoWrite gets stored SAT result3d08"
      },
      {
        "va": 1138512,
        "bytes": "880940b94acd45f9088800b9",
        "meaning": "SAT+8 to VideoExif88"
      },
      {
        "va": 1140932,
        "bytes": "53c5ff97600a5ef949d0ff9768065ef962765ef9637e5ef9e40300aa60861ef9e00308aae10314aa71b8ff9760065ef99bcaff97",
        "meaning": "ColorSync/GetSAT stored3d08 before ColorPreference"
      },
      {
        "va": 1566920,
        "bytes": "08379a524800a0720000088bc0035fd6",
        "meaning": "GetSAT returns ColorSync2d1b8"
      },
      {
        "va": 1567492,
        "bytes": "08379a524800a0721500088b",
        "meaning": "MainProcess SAT base2d1b8"
      },
      {
        "va": 1567540,
        "bytes": "481440b9a80a00b9",
        "meaning": "SAT CCT from SkinGrayCombRes14"
      },
      {
        "va": 1952572,
        "bytes": "00702391c0035fd6",
        "meaning": "GetVideoExif manager8dc"
      },
      {
        "va": 1952348,
        "bytes": "000c4ab9c0035fd6",
        "meaning": "GetCCT managera0c distinct"
      },
      {
        "va": 1867396,
        "bytes": "681240f9280800b4800a40f96403fd97681240f9e10300aa8224805294248052e00308aa0a0efd97742a00b941000014",
        "meaning": "GetParam7 copies VideoExif124"
      },
      {
        "va": 1092080,
        "bytes": "b01400d0115a44f910c2229120021fd6",
        "meaning": "GetSAT PLT"
      },
      {
        "va": 1084448,
        "bytes": "b01400f011e644f91022279120021fd6",
        "meaning": "GetVideoExif PLT"
      },
      {
        "va": 1067696,
        "bytes": "d01400b0118a44f91042249120021fd6",
        "meaning": "ColorPreference PLT"
      }
    ]
  }
}''')

def read_va(data,loads,va,n):
    off=next(o+va-v for o,v,z in loads if v<=va and va+n<=v+z)
    return data[off:off+n]

def plt_name(data,address):
    h=struct.unpack_from('<16sHHIQQQIHHHHHH',data)
    sec=[struct.unpack_from('<IIQQQQIIQQ',data,h[6]+i*h[11]) for i in range(h[12])]
    names=sec[h[13]];nt=data[names[4]:names[4]+names[5]]
    def text(tab,start):return tab[start:tab.index(b'\0',start)].decode()
    named={text(nt,x[0]):x for x in sec};plt=named['.plt'];rela=named['.rela.plt']
    index=(address-plt[3]-32)//16;assert address==plt[3]+32+index*16 and index>=0
    _,info,_=struct.unpack_from('<QQq',data,rela[4]+index*24)
    sym=sec[rela[6]];st=sec[sym[6]];tab=data[st[4]:st[4]+st[5]]
    name=struct.unpack_from('<I',data,sym[4]+(info>>32)*24)[0]
    return text(tab,name)

def main():
    files={}
    for name,spec in SPECS.items():
        data=(ROOT/spec['path']).read_bytes();assert hashlib.sha256(data).hexdigest()==spec['sha256'],name+' SHA'
        loads,bid=elf_loads_and_id(data);assert bid==spec['buildId'],name+' BuildID'
        for site in spec['sites']:
            assert read_va(data,loads,site['va'],len(site['bytes'])//2).hex()==site['bytes'],(name,hex(site['va']))
        files[name]=(data,loads)
    for key,table in [('source_core',0x16de0f8),('target_core',0x16a2088)]:
        data,loads=files[key];ptr,_,count=struct.unpack('<QQQ',read_va(data,loads,table,24))
        assert read_va(data,loads,ptr,7)==b'awbCCT\0' and count==42
    for key,addresses in [('source_awb_core',[0x128d80,0x126860,0x1279d0]),('target_awb_core',[0x10a9f0,0x108c20,0x104ab0])]:
        resolved=[plt_name(files[key][0],a) for a in addresses]
        assert resolved==['_ZN9ColorSync16GetSATAlgoResultEv','_ZN19CAWBCoreDataManager15GetAWBVideoExifEv','_ZN15ColorPreference11MainProcessEP10AwbParamInPK14StatFilterInfoPK16AwbWpCorrectInfoPK11SATAlgoInfo'],resolved
    assert 0x1c348-0x1c2c0==0x88 and 0x88-0x6c+2==0x1e and 40+2==42
    from check_m9_cct_contract import main as metadata_guards
    metadata_guards()
    result={'passed':True,'offlineOnly':True,'nativeExecuted':False,'metadataWritten':False,'sourceTargetSATVideoExifFieldMatch':True,
      'sameStageDoesNotProveSameAlgorithmOrValue':True,'ordinaryAWBEquivalenceProven':False,'actualCapturePublicationProven':False,
      'correctedOrigin':'Publish x27+b0 is VideoExif+88 because x27=this+1c298 and VideoExif=this+1c2c0',
      'candidate':{'name':'com.xiaomi.camera.videoDebugInfo.awbCCT','type':'BYTE','count':42,'headerU16LE':0x0430,'u32Offset':30,'producerField':'VideoExif+0x88 / ColorSync SATAlgoInfo+8 before ColorPreference'},
      'guardedSites':sum(len(s['sites']) for s in SPECS.values()),'specs':SPECS}
    out=ROOT/'evidence/leica-moment-nezha28/phone-integration/real-cct-videoexif-producer-static-check.json'
    out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'passed':True,'guardedSites':result['guardedSites'],'output':str(out)}))
if __name__=='__main__':main()
