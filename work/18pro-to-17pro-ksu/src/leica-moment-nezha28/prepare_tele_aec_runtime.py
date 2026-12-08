#!/usr/bin/env python3
"""Merge the tested arbitration fallback into the existing private AEC selector."""
import hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parents[1]/'evidence/leica-moment-nezha28/resume-20261010'
rows=json.loads((base/'ksu114/module/source-scripts.json').read_text())
row=next(r for r in rows if r['name']=='field')
source=Path(row['source']).read_text()
assert hashlib.sha256(source.encode()).hexdigest()==row['sha256']
trial=(here/'tele_aec_arbitration_key_trial.js').read_text()
start=trial.index('  /* Private original AEC only:')
end=trial.index('\n  if(r)memcpy',start)
fallback=trial[start:end]
old='  result=original(a,input,info,output);if(r)memcpy(r+28,output,28);return result;'
new='  result=original(a,input,info,output);\n'+fallback+'\n  if(r)memcpy(r+28,output,28);return result;'
assert source.count(old)==1
result=source.replace(old,new)
assert result.replace(new,old)==source
out=base/'evening-color/field-tele-aec.js'
out.write_text(result)
print(out)
