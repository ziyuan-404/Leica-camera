#!/usr/bin/env python3
"""Replay V71's RGB ROI calculation on four manually viewed V72 screenshots."""
from collections import Counter
import hashlib
import json
from PIL import Image, ImageStat
from check_legend_preview_original import ROOT
from check_preview_gpu_visual import percentile


def main():
    evidence = ROOT/'evidence/leica-moment-nezha28'
    pi = evidence/'phone-integration'
    roi = (60,400,1160,1750)
    cases = [('initial','preview-v72-initial.png','1x'),
             ('named07x','preview-v72-m3-07x.png','1x'),
             ('requested5x','preview-v72-m3-5x.png','5x'),
             ('return1x','preview-v72-m3-1x.png','1x')]
    rows = []
    for phase,name,visually_selected in cases:
        path = pi/name
        with Image.open(path) as loaded:
            assert loaded.size == (1220,2656) and loaded.format == 'PNG'
            image = loaded.convert('RGB')
        scene = image.crop(roi)
        pixels = scene.get_flattened_data() if hasattr(scene,'get_flattened_data') else scene.getdata()
        spread = Counter(max(pixel)-min(pixel) for pixel in pixels)
        count = sum(spread.values())
        assert count == 1485000
        mean = sum(v*f for v,f in spread.items())/count
        gt2 = sum(f for v,f in spread.items() if v>2)/count
        rows.append({'phase':phase,'file':str(path),'sizeBytes':path.stat().st_size,
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'pngDimensions':[1220,2656],
            'roi':list(roi),'roiPixels':count,'meanRgb':ImageStat.Stat(scene).mean,
            'meanChannelSpread':mean,'medianChannelSpread':percentile(spread,0.5),
            'p95ChannelSpread':percentile(spread,0.95),'maxChannelSpread':max(spread),
            'fractionSpreadGt2':gt2,'fractionSpreadGt12':sum(f for v,f in spread.items() if v>12)/count,
            'fractionSpreadGt32':sum(f for v,f in spread.items() if v>32)/count,
            'screenshotRoiNearGray':gt2<0.001 and mean<1,
            'uiSelectedZoomFromIndependentManualView':visually_selected,'uiSelectionWasNotOcr':True})
    out = evidence/'preview_gpu_v72_visual_audit.json'
    report = {'passed':True,'trial':'v72','phoneTouched':False,'imagesModified':False,
        'roiReplaySource':str(ROOT/'src/leica-moment-nezha28/check_preview_gpu_visual.py'),
        'roiReplaySourceSha256':hashlib.sha256((ROOT/'src/leica-moment-nezha28/check_preview_gpu_visual.py').read_bytes()).hexdigest(),
        'screenshots':rows,'observedSequence':['near-gray' if r['screenshotRoiNearGray'] else 'color' for r in rows],
        'filename07xHasUi1x':True,'ultrawide07xOutputProven':False,'physicalTelePreviewProven':False,
        'allLensPreviewAccepted':False,
        'limits':['Filename m3-07x shows 1x highlighted and a 1x-like field of view; it does not establish a completed ultrawide switch.',
                  'Requested5x has visible blue/yellow color and Please move farther prompt; physical sensor selection is unproved.',
                  'ROI includes the grayscale near-distance prompt in the 5x scene; it cannot create the measured blue/yellow scene chroma.',
                  'Display screenshot RGB is separate from GPU buffers, SAT semantics, capture output and original-pipeline equivalence.']}
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'passed':True,'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
                      'observedSequence':report['observedSequence']}))


if __name__ == '__main__':
    main()
