#!/usr/bin/env python3
"""Replay existing scene ROI on independently viewed V74/V75 screenshots."""
from collections import Counter
import hashlib
import json
from PIL import Image, ImageStat
from check_legend_preview_original import ROOT
from check_preview_gpu_visual import percentile


def main():
    ev = ROOT/'evidence/leica-moment-nezha28'
    pi = ev/'phone-integration'
    roi = (60,400,1160,1750)
    cases = [('v74Ultra','preview-v74-m3-request07x.png','0.7x'),
             ('v75Initial','preview-v75-initial.png','1x'),
             ('v75Ultra','preview-v75-m3-request07x.png','0.7x')]
    rows = []
    for phase, filename, selected in cases:
        path = pi/filename
        with Image.open(path) as loaded:
            loaded.load()
            assert loaded.size == (1220,2656) and loaded.format == 'PNG'
            scene = loaded.convert('RGB').crop(roi)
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
            'uiSelectedZoomFromIndependentManualView':selected,'uiSelectionWasNotOcr':True})
    assert [r['screenshotRoiNearGray'] for r in rows] == [False,True,True]
    out = ev/'preview_gpu_v75_visual_audit.json'
    report = {'passed':True,'phoneTouched':False,'imagesModified':False,
        'roiReplaySource':str(ROOT/'src/leica-moment-nezha28/check_preview_gpu_visual.py'),
        'roiReplaySourceSha256':hashlib.sha256((ROOT/'src/leica-moment-nezha28/check_preview_gpu_visual.py').read_bytes()).hexdigest(),
        'screenshots':rows,'observedSequence':['color','near-gray','near-gray'],
        'bothUltraScreenshotsHaveUi07x':True,'v75UltraVisiblePreviewNearGray':True,
        'physicalSensorIdentityProvenByPixels':False,'allLensPreviewAccepted':False,'capturePassProven':False,
        'limits':['Independent screenshots have slightly different framing; this is a color/gray state comparison, not pixel alignment or an original-style equivalence test.',
                  'The scene ROI excludes the colored Leica badge, thumbnail and selected zoom text.',
                  'UI0.7x confirms selected UI state; physical sensor identity requires separate registry/request evidence.',
                  'Root reports the V75 shutter tap was not accepted, with no prepareNormalCapture/title/file. It is not evidence of ST/DSAC/capture processing failure.',
                  'This visual result does not establish tele preview, M9 behavior, capture output or full acceptance.']}
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'passed':True,'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
                      'rows':[{k:r[k] for k in ['phase','meanChannelSpread','p95ChannelSpread','maxChannelSpread','fractionSpreadGt2']} for r in rows]}))


if __name__ == '__main__':
    main()
