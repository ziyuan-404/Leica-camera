"""Reuse the OEM RAW fanout for the depth reference; candidate only."""
from pathlib import Path
import copy, hashlib, json
D=Path(__file__).resolve().parent
BASE=D.parent/'series4060-build388-20261104/candidate/module'
PROFILES=('pandora-os4060','myron-os4060','popsicle-os4060','pudding-os4060')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def merge(graph):
 g=copy.deepcopy(graph);links=g['PortLinkages']['Link'];nodes=g['NodesList']['Node'];tee='virtualInstanceLegendRawInput'
 incoming=[l for l in links if l['DstPort']['NodeInstance']==tee]
 outgoing=[l for l in links if l['SrcPort']['NodeInstance']==tee]
 assert len(incoming)==1 and incoming[0]['SrcPort']['NodeInstance']=='AnchorInstanceForMFNR'
 assert len(outgoing)==2
 main=next(l for l in outgoing if l['SrcPort']['PortId']==0)
 depth=next(l for l in outgoing if l['SrcPort']['PortId']==1)
 fan=main['DstPort']['NodeInstance'];assert fan in ('virtualInstance0','virtualInstanceAnchorToGainmap')
 assert depth['DstPort']=={'NodeInstance':'BayerRaw2YuvInstanceForDepthA','PortId':1,'PortFormat':'RAW10'}
 assert not any(l['SrcPort']['NodeInstance']==fan and l['SrcPort']['PortId']==2 for l in links)
 incoming[0]['DstPort']['NodeInstance']=fan
 depth['SrcPort']['NodeInstance']=fan;depth['SrcPort']['PortId']=2
 links.remove(main)
 removed=[n for n in nodes if n['NodeInstance']==tee];assert len(removed)==1
 assert removed[0]['NodeName']=='com.xiaomi.plugin.virtual';nodes.remove(removed[0])
 assert tee not in json.dumps(g)
 # Validate exact allowed edit by reconstructing the input.
 restored=copy.deepcopy(g);oldlinks=graph['PortLinkages']['Link'];oldnodes=graph['NodesList']['Node']
 restored['PortLinkages']['Link']=copy.deepcopy(oldlinks);restored['NodesList']['Node']=copy.deepcopy(oldnodes);assert restored==graph
 changed=[(a,b) for a,b in zip([l for l in oldlinks if l!=next(x for x in oldlinks if x['SrcPort']['NodeInstance']==tee and x['SrcPort']['PortId']==0)],links) if a!=b]
 assert len(changed)==2
 edges={n['NodeInstance']:[] for n in nodes}
 for l in links:edges.setdefault(l['SrcPort']['NodeInstance'],[]).append(l['DstPort']['NodeInstance'])
 active=set();done=set()
 def visit(n):
  assert n not in active,'cycle '+n
  if n in done:return
  active.add(n)
  for child in edges.get(n,[]):visit(child)
  active.remove(n);done.add(n)
 for n in edges:visit(n)
 return g,fan

def main():
 out=D/'graph-candidate';assert not out.exists();out.mkdir();rows=[]
 for profile in PROFILES:
  for name in ('legendbokehsnapshot.json','monopanbokehsnapshot.json'):
   src=BASE/'profiles'/profile/name;original=json.loads(src.read_text());g,fan=merge(original)
   dst=out/profile/name;dst.parent.mkdir(exist_ok=True);dst.write_text(json.dumps(g,ensure_ascii=False,indent=2)+'\n')
   rows.append({'profile':profile,'name':name,'input':str(src),'inputSHA256':sha(src),'outputSHA256':sha(dst),'fanout':fan,'depthPort':2})
 (D/'graph-receipt389.json').write_text(json.dumps({'status':'PASS_EXACT_MERGE_DEPTH_INTO_OEM_FANOUT','version':389,'rows':rows,'runtimeVerified':False,'nodeMasksChanged':False,'metadataWrites':False,'sourceAuxPairingPending':True},indent=2)+'\n')
 print('PASS',len(rows))
if __name__=='__main__':main()
