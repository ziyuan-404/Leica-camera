"""Keep sensor-specific M9 TMC with the already accepted native LTM; no curve edits."""
import hashlib,json,subprocess
from pathlib import Path
S=Path(__file__).resolve().parent
R=S.parents[1]
B=R/'evidence/leica-moment-nezha28/yellow-20261011/ltm-m9-main/native.js'
O=R/'evidence/leica-moment-nezha28/tone-20261012'
def pair(original):
    start=original.index('const nativeColor=new CModule(')+len('const nativeColor=new CModule(')
    code,n=json.JSONDecoder().raw_decode(original[start:])
    old='return profile == 7 && lens == 1 && name == 4;'
    new='return profile == 7 && lens == 1 && (name == 4 || name == 6);'
    assert code.count(old)==1
    revised=code.replace(old,new)
    assert revised.replace(new,old)==code
    candidate=original[:start]+json.dumps(revised)+original[start+n:]
    candidate=candidate.replace("'m9-target-ltm-selected'","'m9-target-ltm-tmc-selected'")
    return candidate,revised

def check_code(revised,folder):
    test='\n#include <assert.h>\nint main(void){unsigned p,l,n;for(p=0;p<10;p++)for(l=0;l<5;l++)for(n=0;n<9;n++)assert(keep_m9_ltm(p,l,n)==(p==7&&l==1&&(n==4||n==6)));return 0;}\n'
    (folder/'route-check.c').write_text(revised+test)
    subprocess.run(['clang','-DCHECK','-Wall','-Wextra','-Werror',str(folder/'route-check.c'),'-o',str(folder/'route-check')],check=True)
    subprocess.run([str(folder/'route-check')],check=True)

def prepare():
    original=B.read_text()
    assert hashlib.sha256(original.encode()).hexdigest()=='475e63b6dc1d1043d87a795e4fc9540663a9b3ada4122747028ad2b97c88e224'
    candidate,revised=pair(original)
    O.mkdir(exist_ok=True)
    (O/'native.js').write_text(candidate)
    check_code(revised,O)
    subprocess.run(['node','--check',str(O/'native.js')],check=True)
    report=dict(sha256=hashlib.sha256(candidate.encode()).hexdigest(),routingCases=450,changedModule='tmc202_sw_v2',scope='pandora main M9 only',curvesEdited=False,exposureEdited=False,m3Unchanged=True,otherLensesUnchanged=True,imageQualityValidated=False)
    (O/'prepare-check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
if __name__=='__main__':prepare()
