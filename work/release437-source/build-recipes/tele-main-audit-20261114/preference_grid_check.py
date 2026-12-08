#!/usr/bin/env python3
"""Compare all bytes of the original 436 pudding tele and main AWB rows."""
import collections, hashlib, importlib.util, json, tarfile
from pathlib import Path
root=Path('/Volumes/d/18pm_camera')
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
p=load('prepare304',root/'work/color304-20261025/prepare_color304b.py')
c=load('policy304',root/'work/color304-20261025/prepare_color_all304.py')
h=p.import_awb_helper()
archive=root/'work/tele-color436-20261114/candidate-436/module/profiles/pudding-os4060/payload-extra.tar'
with tarfile.open(archive) as t:
 def row(stem,mode):
  _,rows=h.parse_tuning_bin(t.extractfile('data/vendor/lcpref/'+stem+'.bin').read())
  found=[x['payload'] for x in rows if x['label']==c.awb_label(mode)]
  if len(found)!=1:raise ValueError('preference row not unique')
  return found[0]
 source=row('pudding_sunny_s5kjn5_tele_i',4);target=row('pudding_sunny_ovx9500_wide_i',1)
readvar=h.transform.__globals__['readvar'];var=h.transform.__globals__['var']
def normalize(blob):
 pos=0; count=0;out=bytearray()
 while pos<len(blob):
  value,pos=readvar(blob,pos)
  if value not in (9600,9800,10000): raise ValueError('unexpected preference')
  out+=var(10000);count+=1
 return bytes(out),count
result=source; paths={}
for grid in (8,10,12):
 for channel in (1,2):
  original=c.awb_values(source,h,grid,channel); donor=c.awb_values(target,h,grid,channel)
  counts=collections.Counter(f'{x}->{y}' for x,y in zip(original,donor))
  paths[f'{grid}:{channel}']=dict(counts)
  result,n=h.transform(result,[grid,2,1,channel,2],normalize)
  if n!=528:raise ValueError('unexpected preference count')
assert result==target
receipt={'status':'PASS_HOST_GRID_BYTES_ONLY','teleSHA256':hashlib.sha256(source).hexdigest(),'mainSHA256':hashlib.sha256(target).hexdigest(),'bytes':len(source),'changedBytes':sum(a!=b for a,b in zip(source,target)),'gridTransitions':paths,'allOtherFieldsEqual':True,'actualRequestSelectedGridProven':False,'deviceCalibrationVerified':False,'gainSemantics':'channel1/2 described R/B in historical calibration code; reciprocal direction empirically measured on historical Pandora main only'}
print(json.dumps(receipt,indent=2))
