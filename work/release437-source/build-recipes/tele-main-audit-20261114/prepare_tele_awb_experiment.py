#!/usr/bin/env python3
"""Prepare isolated Pudding 4060 M9 tele AWB donor-policy experiment.

NOT a device-deployable fix: see receipt for missing actual selector and imaging evidence.
"""
import copy, hashlib, importlib.util, io, json, tarfile
from pathlib import Path

ROOT = Path('/Volumes/d/18pm_camera')
HERE = Path(__file__).resolve().parent
BASE = ROOT / 'work/tele-color436-20261114/candidate-436/module/profiles/pudding-os4060/payload-extra.tar'
OUT = HERE / 'pudding-os4060-tele-awb-experiment.tar'
RECEIPT = HERE / 'tele-awb-experiment.json'
MAIN = 'data/vendor/lcpref/pudding_sunny_ovx9500_wide_i.bin'
TELE = ['data/vendor/lcpref/pudding_ofilm_s5kjn5_tele_ii.bin','data/vendor/lcpref/pudding_sunny_s5kjn5_tele_i.bin']
TELE_SHA = '1babe32fcc5a687f0c155b6c54cd6df63c598e8f22185412a07cbbc1c3c5aba2'
MAIN_SHA = 'e72b6d1f083b4a2ec71c0e8847a97f7c6c12e2bbdbf0fa602fe31247d6f86ff0'

def sha(data): return hashlib.sha256(data).hexdigest()
def imported(name,path):
    spec=importlib.util.spec_from_file_location(name,path); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

def row(data, mode, helper, labels):
    _, rows=helper.parse_tuning_bin(data)
    matches=[x for x in rows if x['label']==labels.awb_label(mode)]
    if len(matches)!=1: raise ValueError('AWB row must be unique')
    return matches[0],rows

if OUT.exists() or RECEIPT.exists(): raise FileExistsError('preserve existing evidence')
helper=imported('prepare304',ROOT/'work/color304-20261025/prepare_color304b.py').import_awb_helper()
labels=imported('policy304',ROOT/'work/color304-20261025/prepare_color_all304.py')
with tarfile.open(BASE,'r:') as src:
    members=src.getmembers()
    if len({m.name for m in members})!=len(members): raise ValueError('duplicate tar members')
    donor,_=row(src.extractfile(MAIN).read(),1,helper,labels)
    if sha(donor['payload'])!=MAIN_SHA or len(donor['payload'])!=30550: raise ValueError('donor identity mismatch')
    changes={}
    for name in TELE:
        data=src.extractfile(name).read(); before,oldrows=row(data,4,helper,labels)
        if sha(before['payload'])!=TELE_SHA or len(before['payload'])!=len(donor['payload']): raise ValueError('tele input mismatch')
        updated=data[:before['payloadStart']]+donor['payload']+data[before['payloadEnd']:]
        after,newrows=row(updated,4,helper,labels)
        assert sha(after['payload'])==MAIN_SHA and len(oldrows)==len(newrows)
        for old,new in zip(oldrows,newrows):
            assert old['labelBytes']==new['labelBytes']
            if old['payloadStart']!=before['payloadStart']: assert old['payload']==new['payload']
        assert data[:before['payloadStart']]==updated[:before['payloadStart']] and data[before['payloadEnd']:]==updated[before['payloadEnd']:]
        changes[name]={'before':sha(data),'after':sha(updated),'data':updated,'offset':before['payloadStart'],'bytes':len(donor['payload'])}
    with tarfile.open(OUT,'x:',format=src.format) as dest:
        for info in members:
            if info.isfile():
                content=changes[info.name]['data'] if info.name in changes else src.extractfile(info).read()
                dest.addfile(copy.copy(info),io.BytesIO(content))
            else: dest.addfile(copy.copy(info))
with tarfile.open(BASE,'r:') as src,tarfile.open(OUT,'r:') as dst:
    left,right=src.getmembers(),dst.getmembers()
    assert len(left)==len(right)
    for a,b in zip(left,right):
        assert (a.name,a.size,a.mode,a.uid,a.gid,a.mtime,a.type,a.linkname)==(b.name,b.size,b.mode,b.uid,b.gid,b.mtime,b.type,b.linkname)
        if a.isfile():
            before=src.extractfile(a).read();after=dst.extractfile(b).read()
            if a.name in changes: assert after==changes[a.name]['data'] and before!=after
            else: assert before==after
receipt={'status':'PASS_HOST_ISOLATED_POLICY_EXPERIMENT_ONLY','baseSHA256':sha(BASE.read_bytes()),'tarSHA256':sha(OUT.read_bytes()),'members':len(left),'modified':{k:{x:y for x,y in v.items() if x!='data'} for k,v in changes.items()},'unchanged':'all other tar member bytes and member metadata, all other lcpref records, sensor calibration/EEPROM, RAW/CFA, JPEG algorithms', 'limits':'No capture log establishes selector hit; no native AWB runtime replay or device captures; 272 Pandora evidence does not validate Xiaomi 17; not a release module or ZIP.'}
RECEIPT.write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
