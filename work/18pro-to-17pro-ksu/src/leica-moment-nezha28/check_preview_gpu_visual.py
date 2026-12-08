#!/usr/bin/env python3
"""Read full-resolution root screenshots and quantify the scene-only RGB ROI."""
import argparse
from collections import Counter
import hashlib
import json
from PIL import Image, ImageStat
from check_legend_preview_original import ROOT


def percentile(histogram, fraction):
    target = sum(histogram.values())*fraction
    count = 0
    for value, frequency in sorted(histogram.items()):
        count += frequency
        if count >= target:
            return value
    raise AssertionError('Empty ROI')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trial',default='v71')
    args = parser.parse_args()
    evidence = ROOT/'evidence/leica-moment-nezha28'
    pi = evidence/'phone-integration'
    actions_path = pi/f'{args.trial}-zoom-actions.jsonl'
    actions = [json.loads(s) for s in actions_path.read_text().splitlines() if s]
    screenshots = [r for r in actions if r['action']=='screenshot']
    assert len(screenshots) == 5
    assert [r['target'] for r in actions if r['action']=='tap-zoom'] == ['0.7x','1x','5x','1x']
    roi = (60,400,1160,1750)
    results = []
    for phase,action in zip(['initial1x','ultrawide07x','back1x','requested5x','final1x'],screenshots):
        path = pi/action['file']
        with Image.open(path) as loaded:
            assert loaded.size == (1220,2656) and loaded.format == 'PNG'
            image = loaded.convert('RGB')
        scene = image.crop(roi)
        pixels = scene.get_flattened_data() if hasattr(scene,'get_flattened_data') else scene.getdata()
        spread = Counter(max(pixel)-min(pixel) for pixel in pixels)
        count = sum(spread.values())
        assert count == 1485000
        mean = sum(value*frequency for value,frequency in spread.items())/count
        gt2 = sum(frequency for value,frequency in spread.items() if value>2)/count
        results.append({
            'phase':phase,'rootScreenshotAction':action,'file':str(path),
            'sizeBytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'pngDimensions':[1220,2656],'roi':list(roi),'roiPixels':count,
            'meanRgb':ImageStat.Stat(scene).mean,
            'channelSpreadDefinition':'max(R,G,B)-min(R,G,B), 8-bit screenshot RGB',
            'meanChannelSpread':mean,'medianChannelSpread':percentile(spread,0.5),
            'p95ChannelSpread':percentile(spread,0.95),'maxChannelSpread':max(spread),
            'fractionSpreadGt2':gt2,
            'fractionSpreadGt12':sum(f for v,f in spread.items() if v>12)/count,
            'fractionSpreadGt32':sum(f for v,f in spread.items() if v>32)/count,
            'screenshotRoiNearGray':gt2<0.001 and mean<1,
        })
    out = evidence/f'preview_gpu_{args.trial}_visual_audit.json'
    report = {
        'passed':True,'trial':args.trial,'phoneTouched':False,'imagesModified':False,
        'actionsSha256':hashlib.sha256(actions_path.read_bytes()).hexdigest(),
        'source':str(actions_path),'screenshots':results,
        'observedSequence':['near-gray' if row['screenshotRoiNearGray'] else 'color' for row in results],
        'limits':['ROI lies inside the full-resolution scene and excludes top/bottom UI and zoom controls.',
                  'Screenshot pixels describe display output, not GPU input/output buffers or original parameter identity.',
                  'Requested 5x does not establish physical tele sensor selection; fallback and carried ISP state remain possible.',
                  'This screenshot sequence does not establish all-lens original M3 preview acceptance.'],
        'physicalTelePreviewProven':False,'allLensPreviewAccepted':False,
    }
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'passed':True,'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
                      'observedSequence':report['observedSequence']}))


if __name__ == '__main__':
    main()
