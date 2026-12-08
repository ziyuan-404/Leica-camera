"""M9 main-only trial: scale original AE targets, retain scene interpolation."""
import argparse,hashlib,json,struct
from pathlib import Path
from inspect_official_awb_tuning import tuning_records,wire
from prepare_m9_calibration import transform
P=Path(__file__).resolve().parents[2]/'evidence/leica-moment-nezha28/yellow-20261011'
parser=argparse.ArgumentParser();parser.add_argument('--two-thirds',action='store_true');args=parser.parse_args()
STOPS=-2/3 if args.two_thirds else -1/3
FACTOR=2**STOPS
NAME='aec-main-minus-two-thirds' if args.two_thirds else 'aec-main-minus-third'
def leaf(data,factor):
    assert len(data)==36
    values=struct.unpack('<9f',data)
    assert all(.59<v<.71 for v in values)
    return struct.pack('<9f',*(v*factor for v in values)),9
src=P/'aec-main-baseline.bin';data=src.read_bytes();assert hashlib.sha256(data).hexdigest()=='d88b5287fedebcc9aa95b6c161b3cc637d2cbc23b458f0264e13db0b4a103828';result=bytearray(data)
records=tuning_records(src)[1];changed=[]
for offset,label,payload in records:
    if label.get(1)!=[550] or label.get(4)!=[7]:continue
    assert hashlib.sha256(payload).hexdigest()=='3e279a13e5e3be4ddfdb9b8809a40cfda3fb8cb89a3d29ecb931aca872317440'
    identity,_=transform(payload,[4,3,2,1],lambda b:leaf(b,1));assert identity==payload
    new,n=transform(payload,[4,3,2,1],lambda b:leaf(b,FACTOR));assert n==9
    a,b=wire(payload),wire(new)
    assert {k:v for k,v in a.items() if k!=4}=={k:v for k,v in b.items() if k!=4}
    a,b=wire(a[4][0]),wire(b[4][0]);assert a[1]==b[1] and a[2]==b[2]
    start=offset+4+struct.unpack_from('<I',data,offset)[0]+4
    assert data[start:start+len(payload)]==payload
    result[start:start+len(payload)]=new;changed.append(label)
assert len(changed)==4
dest=P/(NAME+'.bin');dest.write_bytes(result)
after=tuning_records(dest)[1]
assert len(after)==len(records)
assert sum(a!=b for a,b in zip(records,after))==4
assert all(a==b for a,b in zip(records,after) if not (a[1].get(1)==[550] and a[1].get(4)==[7]))
report={'baseline':hashlib.sha256(data).hexdigest(),'candidate':hashlib.sha256(result).hexdigest(),'targetScaleFactor':FACTOR,'nominalTargetStops':STOPS,'changed':changed,'otherRecordsIdentical':True,'actualExposureChangeNotYetMeasured':True}
(P/(NAME+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report))
