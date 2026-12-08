#!/usr/bin/env python3
"""Correlate original preview time bins with root's five verified lens intervals. Local only."""
import hashlib,json
from datetime import datetime
from zoneinfo import ZoneInfo
from check_v55_heap_stop import ROOT,EV,PI

def stamp(value):return int(datetime.fromisoformat(value).replace(tzinfo=ZoneInfo('Asia/Shanghai')).timestamp()*1000)
def delta(a,b):
 return {k:(v-(b.get(k,0)if isinstance(b.get(k,0),(int,float))else 0))if isinstance(v,(int,float))else delta(v,b.get(k,{}))for k,v in a.items()if isinstance(v,(int,float,dict))}
def main():
 names=['snapshot-run-v67/messages.jsonl','v67-zoom-actions.jsonl','snapshot-combined-v66.js','v67-clock-correlation.json']
 paths=[PI/n for n in names];assert hashlib.sha256(paths[2].read_bytes()).hexdigest()=='111552c9551d390103b7f8122ef604496a1d271157cb73a1e645df890387de9b'
 events=[dict(line=i+1,**r['payload'])for i,l in enumerate(paths[0].read_text().split('\n'))if l and isinstance((r:=json.loads(l)).get('payload'),dict)]
 actions=[json.loads(l)for l in paths[1].read_text().split('\n')if l];taps=[r for r in actions if r.get('action')=='tap-zoom']
 assert [r['target']for r in taps]==['0.7x','1x','5x','1x'],taps
 bins=[r for r in events if r.get('event')=='legend-preview-time-bin'];assert len(bins)>=10
 transitions=[r for r in events if r.get('event')=='legend-preview-state-transition']
 first=next(r['wallMs']for r in transitions if r['kind']=='v1'and r['current']['legendMode']==2)
 intervals=[dict(phase='initial1x',zoom='1x',startMs=first,endMs=stamp(taps[0]['time']))]
 for i,tap in enumerate(taps):intervals.append(dict(phase=['ultrawide07x','back1x','tele5x','final1x'][i],zoom=tap['target'],startMs=stamp(tap['time']),endMs=stamp(taps[i+1]['time'])if i+1<len(taps)else bins[-1]['wallMs']))
 clock=json.loads(paths[3].read_text());low=(float(clock['deviceDate'])-clock['hostAfterEpochSeconds'])*1000;high=(float(clock['deviceDate'])-clock['hostBeforeEpochSeconds'])*1000
 assert 0<=low<=high<1000
 for i,p in enumerate(intervals):
  p['conservativeDeviceStartMs']=p['startMs']if i==0 else p['startMs']+high
  p['conservativeDeviceEndMs']=p['endMs']if i==len(intervals)-1 else p['endMs']+low
 binding=next(r for r in events if r.get('event')=='legend-preview-algorithm-binding');assert binding['sourceIdentityMatches']and binding['owner']['offset']=='0xa0a80'
 ready=next(r for r in events if r.get('event')=='legend-preview-original-ready');assert ready['buildId']=='60ccc9ca97a4613ab439501e5c67698f'
 previous=None;checks=[]
 for row in bins:
  assert row['readOnly']and not row['nativeReads']and not row['nativeCalls']
  assert row['counts']['errors']==0 and row['counts']['activeLinkOverflow']==0
  if previous:
   assert row['deltaEntries']==delta(row['counts']['entries'],previous['counts']['entries'])
   start=previous['wallMs'];end=row['wallMs'];assert end>start
   phases=[p for p in intervals if start>=p['conservativeDeviceStartMs']+1000 and end<=p['conservativeDeviceEndMs']]
   for phase in phases:
    rows={k:row['deltaEntries'][k]for k in ['v1','candy']}
    for k,r in rows.items():
     assert r['calls']>0 and r['returns']>0 and r['nonzeroReturns']==r['readErrors']==0
     assert r['byModeLegend']['preview:2']==r['calls']and r['returnsByModeLegend']['preview:2']==r['returns']and r['zeroReturns']==r['returns']
    fresh=[]
    for kind in ['v1','candy']:
     group=row['states'][kind];assert len(group['latest'])<=8 and group['count']<=16
     observed=[dict(kind=kind,self=self,**v)for self,v in group['latest'].items()if start<=v['wallMs']<=end]
     assert observed,(phase['phase'],kind,row['index'])
     for r in observed:
      s=r['state'];assert s['sourceAlgoMode']==1 and s['legendMode']==2 and s['parameterMode']==3 and s['initialized']==1 and s['bypass']==0
      assert all(int(s[k],16)!=0 for k in ['parameterUtil','parameterTrigger','filter','lut','shading'])
     fresh+=observed
    checks.append(dict(phase=phase['phase'],zoom=phase['zoom'],line=row['line'],binIndex=row['index'],startMs=start,endMs=end,deltaEntries=rows,freshSourceStates=fresh))
  previous=row
 for p in intervals:assert any(r['phase']==p['phase']for r in checks),p
 assert not [r for r in events if r.get('event')=='legend-pruner-source-final-enter']
 out=EV/'v67-original-preview-timeline-audit.json'
 report=dict(passed=True,trial='v67',status='Original source M3 preview dispatch proven in complete time bins for all five requested zoom intervals; pixel appearance separate',sources=[dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())for p in paths],phoneTouched=False,sourcePluginReady=ready,sourceAlgorithmBinding=binding,rootActions=actions,clockCorrelation={**clock,'deviceAheadLowerBoundMs':low,'deviceAheadUpperBoundMs':high},intervals=intervals,completeBins=checks,totalBins=len(bins),originalSnapshotFinalCallsObserved=0,limits=['One root-recorded clock calibration bounds device ahead by243..311ms at that point; it is not a continuous drift proof or per-frame physical sensor read.','One-second settling margin and full bins exclude immediate switch boundaries, but no metadata camera-ID or per-frame physical sensor read is performed.','Source candy0 ignores GPU virtual result; no pixel correctness follows from native return0.','Source M3 legend/ParamMode/LUT presence and dispatch cannot prove upstream sensor ISP tone identity or equivalence.','Screenshot visibility and ROI/color conclusions belong to the independent visual audit.','This observer changes no metadata, return, graph, library or coefficients; persistent integration remains separate.'])
 out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print('PASS original source M3 preview dispatch during all5 zoom intervals; visual acceptance separate');print(hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':main()
