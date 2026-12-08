#!/usr/bin/env python3
"""User-authorized M9-only small calibration, preserving scene-grid selection."""
import argparse,hashlib,json,struct
from pathlib import Path
from inspect_official_awb_tuning import tuning_records,wire,ROOT
P=ROOT/'evidence/leica-moment-nezha28/yellow-20261011'
# ponytail: one paired main-camera scene; calibrate other lenses only with their own evidence.
GAINS={1:0.97,2:1.06}

def readvar(data,pos):
    value=0
    for i in range(10):
        if pos>=len(data):raise ValueError('truncated varint')
        b=data[pos];pos+=1;value|=(b&127)<<(7*i)
        if b<128:return value,pos
    raise ValueError('oversized varint')

def var(value):
    assert 0<=value<2**64
    out=bytearray()
    while value>=128:out.append((value&127)|128);value>>=7
    out.append(value);return bytes(out)

def transform(data,path,leaf):
    """Replace only a known length-delimited path; preserve other bytes exactly."""
    out=bytearray();pos=0;hits=0
    while pos<len(data):
        start=pos;key,pos=readvar(data,pos);kind=key&7;field=key>>3
        if kind==2:
            size,pos=readvar(data,pos);end=pos+size
            if end>len(data):raise ValueError('truncated field')
            if field==path[0]:
                value=data[pos:end]
                if len(path)==1:new,count=leaf(value)
                else:new,count=transform(value,path[1:],leaf)
                assert len(new)==size,'size-preserving calibration required'
                out+=data[start:pos]+new;hits+=count
            else:out+=data[start:end]
            pos=end
        else:
            if kind==0:_,pos=readvar(data,pos)
            elif kind in (1,5):pos+=8 if kind==1 else 4
            else:raise ValueError('unsupported field')
            if pos>len(data):raise ValueError('truncated scalar')
            out+=data[start:pos]
    return bytes(out),hits

def scale_array(data,gain):
    out=bytearray();pos=0;count=0
    while pos<len(data):
        value,pos=readvar(data,pos)
        assert 8000<=value<=14000,'unexpected preference range'
        new=round(value/gain)
        out+=var(new);count+=1
    assert count==11,'expected eleven original CCT knots'
    return bytes(out),count

def calibrate(payload,gains):
    result=payload;counts={}
    for grid in (8,10,12):
        for channel,gain in gains.items():
            assert 0.90<=gain<=1.10
            result,hits=transform(result,[grid,2,1,channel,2],lambda b:scale_array(b,gain))
            assert hits>0
            counts[f'{grid}:{channel}']=hits
    # Other flags, references, bounds and AI switches remain exactly identical.
    a,b=wire(payload),wire(result)
    assert {k:v for k,v in a.items() if k not in (8,10,12)}=={k:v for k,v in b.items() if k not in (8,10,12)}
    return result,counts

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rg',type=float,default=GAINS[1])
    parser.add_argument('--bg',type=float,default=GAINS[2])
    parser.add_argument('--output',type=Path,default=P/'main-preference-calibrated.bin')
    args=parser.parse_args()
    gains={1:args.rg,2:args.bg}
    src=P/'main-preference-baseline.bin';data=src.read_bytes()
    assert hashlib.sha256(data).hexdigest()=='789c68f7e26f413bd1eee150507295432f56e72ec031ee3034f08ae92dca1543'
    records=tuning_records(src)[1];matches=[r for r in records if r[1].get(1)==[22] and r[1].get(2)==[1] and r[1].get(4)==[7]]
    assert len(matches)==1
    offset,label,payload=matches[0]
    identity,_=calibrate(payload,{1:1.,2:1.});assert identity==payload
    new,counts=calibrate(payload,gains)
    assert new!=payload
    labelsize=struct.unpack_from('<I',data,offset)[0];start=offset+4+labelsize+4
    assert data[start:start+len(payload)]==payload
    result=data[:start]+new+data[start+len(payload):]
    dest=args.output;dest.write_bytes(result)
    after=tuning_records(dest)[1]
    assert len(after)==len(records)
    changed=[i for i,(a,b) in enumerate(zip(records,after)) if a!=b]
    assert len(changed)==1 and records[changed[0]][1]==after[changed[0]][1]==label
    assert all(a==b for a,b in zip(records,after) if a[1].get(4)!=[7])
    report={'sha256':hashlib.sha256(result).hexdigest(),'baselineSha256':hashlib.sha256(data).hexdigest(),'gainFactors':gains,'label':label,'changedRecords':len(changed),'gridValueCounts':counts,'m3AndOtherRecordsByteIdentical':True,'sceneReferencesUnchanged':True,'calibratedPayloadSha256':hashlib.sha256(new).hexdigest(),'deviceTested':False}
    (P/'main-calibration-manifest.json' if dest==P/'main-preference-calibrated.bin' else dest.with_suffix('.json')).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
