"""Run the actual embedded route against its old rules, including unchanged inputs."""
import json
from pathlib import Path
import subprocess
import tempfile
from prepare_m3_tele_scene22 import prepare

source = Path(__file__).resolve().parent
baseline = (source.parents[1] / 'evidence/leica-moment-nezha28/tone-20261012/native.js').read_text()
candidate, code = prepare(baseline)
start = baseline.index('const nativeColor=new CModule(') + len('const nativeColor=new CModule(')
old_code, _ = json.JSONDecoder().raw_decode(baseline[start:])
old_code = old_code.replace('route_modes(', 'old_route_modes(')
old_code = old_code.replace('keep_m9_ltm(', 'old_keep_m9_ltm(')
old_code = old_code[old_code.index('int old_route_modes'):old_code.index('\n#ifndef CHECK')]
test = r'''
#include <assert.h>
int main(void) {
 for(unsigned lens=0;lens<=4;lens++)for(unsigned profile=0;profile<=9;profile++)
 for(unsigned sensor=0;sensor<=16;sensor++)for(unsigned scene=0;scene<=40;scene++) {
  Mode input[8]={{0,0},{1,sensor},{2,0},{3,profile},{4,scene},{5,0},{6,0},{7,0}},before[8],copy[8],old_copy[8];
  memcpy(before,input,sizeof input);
  int actual=route_modes(lens,input,8,copy),old=old_route_modes(lens,input,8,old_copy);
  int added=lens==3&&profile==8&&scene==22&&(sensor==1||sensor==8);
  assert(actual==(old||added));assert(!memcmp(input,before,sizeof input));
  if(added){assert(copy[1].value==(sensor==1?4:15));assert(copy[4].value==22);}
  if(actual&&old&&lens==3)assert(!memcmp(copy,old_copy,sizeof copy));
 }
 Mode invalid[8]={{0,0},{1,1},{2,0},{3,8},{4,22},{5,1},{6,0},{7,0}},copy[8];
 assert(!route_modes(3,invalid,8,copy));invalid[5].value=0;
 assert(!route_modes(3,invalid,7,copy));invalid[4].kind=3;
 assert(!route_modes(3,invalid,8,copy));return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='m3-scene22-') as tmp:
    folder=Path(tmp)
    (folder/'candidate.js').write_text(candidate)
    subprocess.run(['node','--check',str(folder/'candidate.js')],check=True)
    (folder/'test.c').write_text(code+'\n'+old_code+'\n'+test)
    subprocess.run(['clang','-DCHECK','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',str(folder/'test.c'),'-o',str(folder/'test')],check=True)
    subprocess.run([str(folder/'test')],check=True)
print('PASS: 34850 old/new combinations; only tele M3 scene22 added, real scene/input preserved')
