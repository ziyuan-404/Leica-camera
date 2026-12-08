#!/usr/bin/env python3
"""Run the unchanged production color math over local source/result JPEG pairs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

import numpy as np
from PIL import Image, ImageCms


HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent
JDK = Path('/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin')
ZIP = Path('/Users/kobbin/Downloads/17 标准版偏色.zip')
HISTORICAL = WORK / 'moment-postcapture-20261111'
CASES = {
    'xiaomi17-ultrawide': (2, '181824', '181953'),
    'xiaomi17-main': (1, '181827', '182022'),
    'xiaomi17-telephoto': (3, '181833', '182054'),
    'xiaomi17pro-warm-positive': (1, HISTORICAL / 'installed-photos/IMG_20261111_201538.jpg',
                                 HISTORICAL / 'm10r-replay/IMG_20261111_201831.jpg'),
    'xiaomi17pro-previously-corrected': (1, HISTORICAL / 'installed-photos/IMG_20261111_201538.jpg',
                                        HISTORICAL / 'm10r-replay/m10r-replayed.jpg'),
}


def original_bytes(input_ref):
    if isinstance(input_ref, Path):
        return input_ref.read_bytes()
    basename = f'IMG_20261113_{input_ref}.jpg'
    with zipfile.ZipFile(ZIP) as archive:
        names = [name for name in archive.namelist() if Path(name).name == basename]
        if len(names) != 1:
            raise ValueError(f'Expected one ZIP member for {basename}')
        return archive.read(names[0])


def source_and_result(left, right, common_icc):
    original = Image.open(io.BytesIO(left))
    enhanced = Image.open(io.BytesIO(right))
    original_icc = original.info['icc_profile']
    enhanced_icc = enhanced.info['icc_profile']
    original.draft('RGB', (original.width // 4, original.height // 4))
    destination = original_icc if common_icc == 'source' else enhanced_icc
    destination_profile = ImageCms.ImageCmsProfile(io.BytesIO(destination))

    def align(image, source_icc):
        rgb = image.convert('RGB')
        if source_icc != destination:
            rgb = ImageCms.profileToProfile(rgb, ImageCms.ImageCmsProfile(io.BytesIO(source_icc)),
                                           destination_profile, outputMode='RGB')
        return rgb.convert('RGBA')

    aligned = align(original, original_icc), align(enhanced, enhanced_icc)
    return (*aligned, hashlib.sha256(original_icc).hexdigest(), hashlib.sha256(enhanced_icc).hexdigest())


def metrics(source, enhanced, corrected):
    dimensions = (min(source.width, 768), min(source.height, 1024))
    frames = [np.asarray(image.convert('RGB').resize(dimensions, Image.Resampling.BOX), dtype=np.float64)
              for image in (source, enhanced, corrected)]
    rgb = frames[0]
    maximum, minimum = rgb.max(axis=2), rgb.min(axis=2)
    mask = (maximum - minimum <= 16) & (minimum >= 60) & (maximum <= 220)
    if mask.sum() < 50:
        raise ValueError('Insufficient neutral metric samples')

    def ratios(frame):
        red, green, blue = frame[mask].T
        valid = green > 0
        return {'medianRG': round(float(np.median(red[valid] / green[valid])), 5),
                'medianBG': round(float(np.median(blue[valid] / green[valid])), 5),
                'medianLuma': round(float(np.median(.229 * red + .692 * green + .079 * blue)), 3)}

    return {'samplePixels': int(mask.sum()), **dict(zip(('source', 'enhanced', 'replay'), map(ratios, frames)))}


def replay(case, classes, temporary, mode, common_icc):
    sensor, source_ref, result_ref = case
    left, right = original_bytes(source_ref), original_bytes(result_ref)
    source, enhanced, source_icc, enhanced_icc = source_and_result(left, right, common_icc)
    left_path, right_path, result_path = (temporary / f'{name}.rgba' for name in ('source', 'enhanced', 'corrected'))
    left_path.write_bytes(source.tobytes())
    right_path.write_bytes(enhanced.tobytes())
    command = [JDK / 'java', '-Xmx1g', '-XX:MaxDirectMemorySize=512m', '-cp', classes,
               'com.kobbin.leicaflavor.Replay', left_path, str(source.width), str(source.height),
               right_path, str(enhanced.width), str(enhanced.height), str(sensor), mode, result_path]
    process = subprocess.run(command, capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError(f'Java replay failed for {source_ref}: {process.stderr}')
    java = process.stdout.splitlines()
    before_pixels = hashlib.sha256(right_path.read_bytes()).hexdigest()
    result_pixels = result_path.read_bytes()
    after_pixels = hashlib.sha256(result_pixels).hexdigest()
    corrected = Image.frombytes('RGBA', enhanced.size, result_pixels)
    if any(line.startswith('applied=false') for line in java) and before_pixels != after_pixels:
        raise ValueError(f'Skipped replay changed pixels for {source_ref}')
    return {'sourceSHA256': hashlib.sha256(left).hexdigest(), 'enhancedSHA256': hashlib.sha256(right).hexdigest(),
            'sourceIccSHA256': source_icc, 'enhancedIccSHA256': enhanced_icc, 'sensorType': sensor,
            'beforeRgbaSHA256': before_pixels, 'afterRgbaSHA256': after_pixels,
            'sample': metrics(source, enhanced, corrected), 'java': java}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('production_source', type=Path)
    parser.add_argument('--mode', choices=['legacy', 'measured'], default='measured')
    parser.add_argument('--common-icc', choices=['source', 'result'], default='result')
    parser.add_argument('--case', choices=CASES, action='append')
    parser.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    production = args.production_source.resolve()
    if production.name != 'M9NeutralCorrection.java':
        raise ValueError('Expected the production M9NeutralCorrection.java')
    digest = hashlib.sha256(production.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='leica-color-host-replay-') as scratch:
        temporary = Path(scratch)
        classes = temporary / 'classes'
        subprocess.run([JDK / 'javac', '-d', classes, production, HERE / 'Replay.java',
                        *sorted((HERE / 'android/graphics').glob('*.java'))], check=True)
        if args.synthetic:
            subprocess.run([JDK / 'java', '-cp', classes, 'com.kobbin.leicaflavor.Replay', 'synthetic'], check=True)
            return
        rows = {key: replay(CASES[key], classes, temporary, args.mode, args.common_icc)
                for key in (args.case or CASES)}
    assert hashlib.sha256(production.read_bytes()).hexdigest() == digest, 'Production source changed during replay'
    print(json.dumps({'productionSHA256': digest, 'mode': args.mode, 'commonICC': args.common_icc,
                      'cases': rows}, indent=2))


if __name__ == '__main__':
    main()
